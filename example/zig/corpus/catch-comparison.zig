const std = @import("std");
fn read() !void { return error.Empty; }

pub fn main() void {
    read() catch |err| std.debug.print("{}\n", .{err == error.Empty});
}
