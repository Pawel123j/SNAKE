using Avalonia;
using Xunit;

namespace ElegantSnake.Tests
{
    public class BoardGeometryTests
    {
        [Theory]
        [InlineData(25, 25, 618, 678)]
        [InlineData(26, 25, 642, 678)]
        [InlineData(-1, 0, -6, 78)]
        public void CellToRect_MapsGridCoordinatesWithoutClamping(int column, int row, int x, int y)
        {
            var cell = new PixelPoint(column, row);
            Assert.Equal(new Rect(x, y, 24, 24), BoardGeometry.CellToRect(cell, 0));
            Assert.Equal(new Rect(x + 4, y + 4, 16, 16), BoardGeometry.CellToRect(cell, 4));
        }
    }
}
