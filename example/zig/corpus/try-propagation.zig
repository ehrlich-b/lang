const std = @import("std");
fn inner() !void { return error.Denied; }
fn outer() !void {
    try inner();
    std.debug.print("unreached", .{});
}

pub fn main() void {
    outer() catch |err| std.debug.print("{s}\n", .{@errorName(err)});
}
