// Output: "9 count=4 str ok nil\n"
package main

import "fmt"

type Number struct{ N int }
type Namer interface{ Name(int) int }

func (n Number) Name(x int) int { return n.N + x }
func describe(v any) string {
	switch n := v.(type) {
	case Number:
		return fmt.Sprintf("count=%d", n.N)
	case string:
		return "str " + n
	case nil:
		return "nil"
	default:
		return "unknown"
	}
}

func main() {
	var x Namer = Number{4}
	fmt.Println(x.Name(5), describe(x), describe("ok"), describe(nil))
}
