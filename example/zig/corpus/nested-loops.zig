const std = @import("std");

pub fn main() void {
    var i: u8 = 1;
    var total: u16 = 0;
    while (i < 4) : (i += 1) {
        var j: u8 = 1;
        while (j < 3) : (j += 1) {
            total += i * j;
        }
    }
    std.debug.print("{d}\n", .{total});
}
