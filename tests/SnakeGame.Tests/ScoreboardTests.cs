using System;
using System.IO;
using Xunit;

namespace ElegantSnake.Tests
{
    /// <summary>
    /// Testy tabeli wyników. Każdy działa we własnym katalogu tymczasowym —
    /// nigdy w prawdziwym katalogu danych aplikacji, żeby nie nadpisać
    /// rekordów gracza i nie zależeć od tego, co już tam leży.
    /// </summary>
    public sealed class ScoreboardTests : IDisposable
    {
        private readonly string workDir =
            Path.Combine(Path.GetTempPath(), "snake-scores-" + Guid.NewGuid().ToString("N"));

        private Scoreboard NewBoard() => new Scoreboard(workDir);

        public void Dispose()
        {
            try
            {
                if (Directory.Exists(workDir))
                    Directory.Delete(workDir, recursive: true);
            }
            catch
            {
                // Sprzątanie katalogu tymczasowego nie może wywrócić testu.
            }
        }

        [Fact]
        public void Load_RejectsOversizedInputWithoutAcceptingPartialScores()
        {
            Directory.CreateDirectory(workDir);
            string path = Path.Combine(workDir, "scores.txt");
            File.WriteAllText(path, "125\n" + new string(' ', 16 * 1024));
            var board = NewBoard();
            board.Load();
            Assert.Empty(board.Scores);

            File.WriteAllText(path, "125\n40\n");
            board.Load();
            Assert.Equal(new[] { 125, 40 }, board.Scores);
        }

        [Fact]
        public void Best_IsZero_WhenEmpty()
        {
            Assert.Equal(0, NewBoard().Best);
        }

        [Fact]
        public void Add_SortsDescending()
        {
            var board = NewBoard();

            board.Add(30);
            board.Add(100);
            board.Add(60);

            Assert.Equal(new[] { 100, 60, 30 }, board.Scores);
            Assert.Equal(100, board.Best);
        }

        [Fact]
        public void Add_KeepsOnlyTopFive()
        {
            var board = NewBoard();

            for (int score = 10; score <= 100; score += 10)
                board.Add(score);

            Assert.Equal(Scoreboard.MaxEntries, board.Scores.Count);
            Assert.Equal(new[] { 100, 90, 80, 70, 60 }, board.Scores);
        }

        [Fact]
        public void Add_RejectsNonPositiveScores()
        {
            var board = NewBoard();

            Assert.False(board.Add(0));
            Assert.False(board.Add(-5));
            Assert.Empty(board.Scores);
        }

        [Fact]
        public void Add_ReturnsFalse_WhenScoreDoesNotBeatTopFive()
        {
            var board = NewBoard();
            for (int score = 50; score <= 90; score += 10)
                board.Add(score);   // pełna piątka: 90, 80, 70, 60, 50

            Assert.False(board.Add(10));
            Assert.True(board.Add(95));
        }

        [Fact]
        public void Load_ReadsBackSavedScores()
        {
            var first = NewBoard();
            first.Add(40);
            first.Add(120);

            var second = NewBoard();
            second.Load();

            Assert.Equal(new[] { 120, 40 }, second.Scores);
        }

        [Fact]
        public void Load_IgnoresGarbageLines()
        {
            Directory.CreateDirectory(workDir);
            File.WriteAllLines(Path.Combine(workDir, "scores.txt"),
                new[] { "70", "to nie liczba", "", "-3", "0", "110" });

            var board = NewBoard();
            board.Load();

            // Zostają tylko wartości dodatnie, posortowane malejąco.
            Assert.Equal(new[] { 110, 70 }, board.Scores);
        }

        [Theory]
        [InlineData("bad\n0\n-3", new int[] { 5 })]
        [InlineData("bad\n0\n-3\n110", new int[] { 110, 5 })]
        public void Add_AfterLoadingDamagedScores_PersistsOnlyValidEntries(string contents, int[] expected)
        {
            Directory.CreateDirectory(workDir);
            string scorePath = Path.Combine(workDir, "scores.txt");
            string orphanPath = Path.Combine(workDir, ".scores-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.tmp");
            const string orphanContents = "9999\nbad";
            File.WriteAllText(scorePath, contents);
            File.WriteAllText(orphanPath, orphanContents);

            var board = NewBoard();
            board.Load();
            Assert.True(board.Add(5));

            var reopened = NewBoard();
            reopened.Load();
            Assert.Equal(expected, reopened.Scores);
            Assert.Equal(Array.ConvertAll(expected, value => value.ToString()), File.ReadAllLines(scorePath));
            Assert.Equal(orphanContents, File.ReadAllText(orphanPath));
        }

        [Fact]
        public void ScoredGame_SurvivesANewScoreboardInstance()
        {
            var game = new SnakeGame(DifficultySettings.For(Difficulty.Normal));
            game.PlaceFood(new Avalonia.PixelPoint(9, 12), FoodType.Bonus);
            Assert.Equal(StepResult.Ate, game.Step());
            game.PlaceFood(new Avalonia.PixelPoint(10, 12), FoodType.Normal);
            Assert.Equal(StepResult.Ate, game.Step());
            NewBoard().Add(game.Score);
            var reopened = NewBoard();
            reopened.Load();
            Assert.Equal(40, reopened.Best);
            Assert.Empty(Directory.GetFiles(workDir, ".scores-*.tmp"));
        }

        [Fact]
        public void FailedWrite_PreservesThePreviousScoreFile()
        {
            if (!OperatingSystem.IsLinux()) return;
            var board = NewBoard();
            board.Add(40);
            var previousMode = File.GetUnixFileMode(workDir);
            File.SetUnixFileMode(workDir, UnixFileMode.UserRead | UnixFileMode.UserExecute);
            try
            {
                board.Add(80);
                var reloaded = NewBoard();
                reloaded.Load();
                Assert.Equal(40, reloaded.Best);
            }
            finally { File.SetUnixFileMode(workDir, previousMode); }
        }

        [Fact]
        public void Load_OnMissingFile_LeavesBoardEmpty()
        {
            var board = NewBoard();
            board.Load();

            Assert.Empty(board.Scores);
            Assert.Equal(0, board.Best);
        }
    }
}
