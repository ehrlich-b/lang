const std = @import("std");
const Rect = struct { width: u16, height: u16 };
fn resize(width: u16) Rect { return Rect{ .width = width, .height = width + 1 }; }
fn area(shape: Rect) u16 { return shape.width * shape.height; }

pub fn main() void {
    const dimensions = resize(8);
    std.debug.print("{d}\n", .{area(dimensions)});
}
