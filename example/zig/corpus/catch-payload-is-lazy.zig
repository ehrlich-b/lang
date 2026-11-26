const std = @import("std");
fn load(ok: bool) !u8 {
    if (ok) { return 5; }
    return error.Missing;
}
fn replacement() u8 {
    std.debug.print("replacement\n", .{});
    return 9;
}

pub fn main() void {
    std.debug.print("{d} {d}\n", .{load(true) catch replacement(), load(false) catch replacement()});
}
