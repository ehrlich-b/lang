const std = @import("std");
fn fact(n: u16) u16 {
    if (n <= 1) { return 1; }
    return n * fact(n - 1);
}

pub fn main() void {
    std.debug.print("{d}\n", .{fact(7)});
}
