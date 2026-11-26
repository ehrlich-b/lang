const std = @import("std");
fn again(n: u8) bool {
    std.debug.print("test {d}\n", .{n});
    return n < 3;
}

pub fn main() void {
    var n: u8 = 0;
    while (again(n)) { n += 1; }
    std.debug.print("done {d}\n", .{n});
}
