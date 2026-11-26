const std = @import("std");
const Kind = enum { primary, secondary };
fn select(primary: bool) Kind {
    if (primary) { return .primary; }
    return .secondary;
}

pub fn main() void {
    const selected = select(false);
    std.debug.print("{}\n", .{selected == Kind.secondary});
}
