const std = @import("std");
fn load() !u16 { return error.Missing; }

pub fn main() void {
    const result = load() catch 99;
    std.debug.print("{d}\n", .{result});
}
