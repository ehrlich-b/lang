const std = @import("std");

pub fn main() void {
    defer std.debug.print("unreached\n", .{});
    std.debug.print("exit 19\n", .{});
    std.process.exit(19);
}
