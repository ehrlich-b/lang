const std = @import("std");
fn signup(enabled: bool) i16 {
    var score: i16 = 12;
    if (enabled) { score += 7; }
    return score;
}

pub fn main() void {
    std.debug.print("{d} {d}\n", .{signup(true), signup(false)});
}
