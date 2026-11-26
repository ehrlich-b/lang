const std = @import("std");
fn inner() !u16 { return 27; }
fn outer() !u16 {
    const value = try inner();
    return value + 2;
}

pub fn main() !void {
    const value = try outer();
    std.debug.print("{d}\n", .{value});
}
