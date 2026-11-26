const std = @import("std");
fn echo(n: u8) void { std.debug.print("value={d}\n", .{n}); }

pub fn main() void {
    echo(7);
    return;
}
