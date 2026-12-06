"""Place solids along the surveyed tunnel centreline and bank the lane paint."""
from bisect import bisect_right

from unrender.geometry.solids import Batch as SolidBatch

START, END = -90., 2800.


class Batch(SolidBatch):
    def __init__(self, layout):
        self.stations, self.offsets = zip(*layout['centerline'])
        self.crossfall = layout['crossfall']
        super().__init__(self.stations, transform=self.place)

    def shift(self, y):
        i = bisect_right(self.stations, y)
        if i == 0:
            return self.offsets[0]
        if i == len(self.stations):
            return self.offsets[-1]
        t = (y - self.stations[i-1]) / (self.stations[i] - self.stations[i-1])
        return self.offsets[i-1] * (1-t) + self.offsets[i] * t

    def place(self, vertex):
        x, y, z = vertex
        return x + self.shift(y), y, z

    def stripe(self, name, mat, x, width, y0, y1):
        x0, x1 = x - width/2, x + width/2
        z0, z1 = self.crossfall*x0, self.crossfall*x1
        self.span(name, mat, y0, y1, [(x0, z0+.001), (x1, z1+.001),
                                      (x1, z1+.003), (x0, z0+.003)])
