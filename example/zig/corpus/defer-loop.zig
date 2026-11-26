const std = @import("std");

pub fn main() void {
    const values: []const u8 = &.{2, 3, 5};
    for (values) |value| {
        defer std.debug.print("cleanup {d}\n", .{value});
        std.debug.print("body {d}\n", .{value});
    }
}
