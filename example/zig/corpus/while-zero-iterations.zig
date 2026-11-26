const std = @import("std");

pub fn main() void {
    var x: u8 = 0;
    while (x > 0) { x -= 1; }
    std.debug.print("{d}\n", .{x});
}
