"""Check that a player package zip holds exactly the files a player needs.

Usage: python scripts/check_package.py snake-win-x64.zip win-x64

The release publishes one self-contained single-file executable per platform,
so a package must contain `<rid>/Snake.exe` (Windows) or `<rid>/Snake` (Linux),
may contain the matching `Snake.pdb`, and nothing else. A loose `Snake.dll`
or native library would mean that single-file publishing silently broke and the
player would get a folder that only works next to the build output.
"""
import argparse
import hashlib
import json
from pathlib import Path
import stat
import struct
import sys
import zipfile

MAIN = {"win-x64": "Snake.exe", "linux-x64": "Snake"}
# A self-contained .NET 10 + Avalonia + Skia binary is ~95 MB; a framework-
# dependent build would be a few MB, which is exactly what this rules out.
MIN_MAIN_BYTES = 40 * 1024 * 1024


def check_pe(data):
    # IMAGE_DOS_HEADER.e_lfanew -> "PE\0\0", IMAGE_FILE_HEADER.Machine,
    # optional header Subsystem (2 = Windows GUI, i.e. no console window).
    assert data[:2] == b"MZ", "Snake.exe is not a Windows executable (no MZ header)"
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    assert data[pe:pe + 4] == b"PE\0\0", "Snake.exe has no PE signature"
    machine = struct.unpack_from("<H", data, pe + 4)[0]
    assert machine == 0x8664, f"Snake.exe is not x64 (machine 0x{machine:04x})"
    subsystem = struct.unpack_from("<H", data, pe + 24 + 68)[0]
    assert subsystem == 2, f"Snake.exe is not a GUI app (subsystem {subsystem})"
    return {"format": "PE32+", "machine": "x64", "subsystem": "windows-gui"}


def check_elf(data, info):
    assert data[:4] == b"\x7fELF", "Snake is not a Linux executable (no ELF header)"
    assert data[4] == 2, "Snake is not a 64-bit ELF"
    machine = struct.unpack_from("<H", data, 18)[0]
    assert machine == 62, f"Snake is not x86-64 (e_machine {machine})"
    mode = info.external_attr >> 16
    assert mode & stat.S_IXUSR, "Snake has no executable bit in the zip"
    return {"format": "ELF64", "machine": "x86-64", "mode": oct(mode & 0o777)}


def check_package(zip_path, rid):
    main = MAIN[rid]
    allowed = {f"{rid}/{main}", f"{rid}/Snake.pdb"}
    with zipfile.ZipFile(zip_path) as archive:
        bad = archive.testzip()
        assert bad is None, f"Corrupted entry in zip: {bad}"
        files = {i.filename: i for i in archive.infolist() if not i.is_dir()}
        for name in files:
            # Zip-slip and Windows path quirks would break extraction for players.
            assert "\\" not in name and not name.startswith("/") and ".." not in name.split("/"), \
                f"Unsafe path in zip: {name}"
        unexpected = sorted(set(files) - allowed)
        assert not unexpected, f"Unexpected files in package: {unexpected}"
        entry = f"{rid}/{main}"
        assert entry in files, f"Missing {entry}; package has {sorted(files)}"
        info = files[entry]
        assert info.file_size >= MIN_MAIN_BYTES, \
            f"{entry} is only {info.file_size} bytes; is it really self-contained?"
        data = archive.read(entry)
        binary = check_pe(data) if rid.startswith("win") else check_elf(data, info)
    return {
        "zip": Path(zip_path).name,
        "zip_sha256": hashlib.sha256(Path(zip_path).read_bytes()).hexdigest(),
        "files": {name: files[name].file_size for name in sorted(files)},
        "main": entry,
        "binary": binary,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("zip", type=Path)
    parser.add_argument("rid", choices=sorted(MAIN))
    parser.add_argument("--json", type=Path, help="write the manifest here")
    args = parser.parse_args()
    try:
        manifest = check_package(args.zip, args.rid)
    except AssertionError as error:
        print(f"Package check failed: {error}", file=sys.stderr)
        sys.exit(1)
    text = json.dumps(manifest, indent=2)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text + "\n")
    print(text)
    print(f"{args.zip.name}: package contents OK")
