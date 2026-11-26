const std = @import("std");

pub fn main() void {
    std.debug.print("{d}\n", .{@as(i64, -9223372036854775808)});
}
