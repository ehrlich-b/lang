const std = @import("std");

pub fn main() void {
    var n: u8 = 0;
    var sum: u16 = 0;
    while (n < 5) : (n += 1) { sum += n; }
    std.debug.print("{d}\n", .{sum});
}
