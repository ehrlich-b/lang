const std = @import("std");
fn inner() !void { return error.Cold; }
fn outer() !void {
    defer std.debug.print("outer\n", .{});
    {
        defer std.debug.print("inner\n", .{});
        try inner();
    }
    std.debug.print("unreached\n", .{});
}

pub fn main() void {
    outer() catch |failure| std.debug.print("caught {s}\n", .{@errorName(failure)});
}
