const std = @import("std");
fn amount(ok: bool) !u16 {
    if (ok) { return 15; }
    return error.Missing;
}

pub fn main() void {
    const result = amount(true) catch 6;
    std.debug.print("{d}\n", .{result});
}
