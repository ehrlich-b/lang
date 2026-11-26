const std = @import("std");
fn choose(start: u8) u8 {
    var value = start;
    defer {
        value += 4;
        std.debug.print("defer {d}\n", .{value});
    }
    return value;
}

pub fn main() void {
    std.debug.print("result {d}\n", .{choose(7)});
}
