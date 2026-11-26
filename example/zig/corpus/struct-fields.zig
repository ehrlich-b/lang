const std = @import("std");
const Point = struct { x: i16, y: i16 };

pub fn main() void {
    const point = Point{ .x = -3, .y = 18 };
    std.debug.print("{d} {d}\n", .{point.x, point.y});
}
