const std = @import("std");

pub fn main() void {
    var n: i64 = 2;
    const before = n;
    n = 20;
    std.debug.print("{d} {d}\n", .{before, n});
}
