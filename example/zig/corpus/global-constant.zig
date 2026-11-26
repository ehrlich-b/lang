const std = @import("std");
const extra: i16 = 12;
const base = -30;

pub fn main() void {
    std.debug.print("{d}\n", .{base + extra});
}
