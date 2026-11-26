const std = @import("std");
const Tier = enum { bronze, silver, gold };
fn ratio(tier: Tier) u8 { return switch (tier) { .gold => 5, else => 1 }; }

pub fn main() void {
    std.debug.print("{d} {d}\n", .{ratio(.silver), ratio(.gold)});
}
