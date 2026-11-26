const std = @import("std");

pub fn main() void {
    defer std.debug.print("outer\n", .{});
    {
        defer std.debug.print("inner\n", .{});
        std.debug.print("block\n", .{});
    }
    std.debug.print("after\n", .{});
}
