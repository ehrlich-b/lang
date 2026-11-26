const std = @import("std");

pub fn main() void {
    var n: u8 = 4;
    while (n > 0) {
        std.debug.print("{d}\n", .{n});
        n -= 1;
    }
}
