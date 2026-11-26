const std = @import("std");
fn operation() !void { return error.Nope; }

pub fn main() void {
    operation() catch std.process.exit(7);
}
