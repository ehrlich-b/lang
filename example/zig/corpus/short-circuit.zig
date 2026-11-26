const std = @import("std");
fn mark() bool {
    std.debug.print("mark\n", .{});
    return true;
}

pub fn main() void {
    std.debug.print("{} {} {} {}\n", .{false and mark(), true or mark(), true and mark(), false or mark()});
}
