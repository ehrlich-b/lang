const std = @import("std");
fn even(n: u8) bool {
    if (n == 0) { return true; } else { return odd(n - 1); }
}
fn odd(n: u8) bool {
    if (n == 0) { return false; } else { return even(n - 1); }
}

pub fn main() void {
    std.debug.print("{} {}\n", .{even(9), odd(9)});
}
