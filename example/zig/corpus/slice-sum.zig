const std = @import("std");

pub fn main() void {
    const values: []const u16 = &.{1, 3, 5, 7};
    var total: u16 = 0;
    for (values) |value| { total += value; }
    std.debug.print("{d}\n", .{total});
}
