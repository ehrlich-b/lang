const std = @import("std");
fn operation() !void { return error.Missing; }

pub fn main() !void {
    defer std.debug.print("cleanup\n", .{});
    try operation();
}
