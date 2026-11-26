const std = @import("std");

pub fn main() void {
    const x: i8 = -128;
    const y: i16 = -32768;
    const z: i32 = -2147483648;
    std.debug.print("{d} {d} {d}\n", .{x, y, z});
}
