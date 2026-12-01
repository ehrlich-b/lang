package main

import "fmt"

type Number = int
type NamedFunc func(int)
type Counter int

func plain(n int)               {}
func (c Counter) Add(n int) int { return int(c) + n }

func check(v any) {
	switch f := v.(type) {
	case nil:
		fmt.Println("nil interface")
	case func():
		fmt.Println("no args")
	case func(Number):
		fmt.Println("int arg", f == nil)
	case NamedFunc:
		fmt.Println("named func")
	case func([]int):
		fmt.Println("slice arg")
	case func(...int):
		fmt.Println("variadic")
	case func(int) int:
		fmt.Println("int result", f(3))
	case func(int, int) (int, string):
		n, s := f(2, 3)
		fmt.Println(n, s)
	case func(func(struct{ N int }) interface {
		M()
		N()
	}):
		fmt.Println("nested signature")
	case func(...any) (int, error):
		fmt.Println("fmt function")
	default:
		fmt.Println("miss")
	}
}

func main() {
	check(plain)
	check(func() {})
	var typedNil func(int)
	check(typedNil)
	check(nil)
	check(NamedFunc(plain))
	check(func([]int) {})
	check(func(...int) {})
	check(Counter(4).Add)
	check(func(a, b int) (n int, s string) { return a + b, "values" })
	check(func(f func(struct{ N int }) interface {
		N()
		M()
	}) {})
	check(fmt.Println)

	var v any = plain
	_, match := v.(func(int))
	missing, miss := v.(func())
	fmt.Println(match, missing == nil, miss)
}

// Output: "int arg false\nno args\nint arg true\nnil interface\nnamed func\nslice arg\nvariadic\nint result 7\n5 values\nnested signature\nfmt function\ntrue true false\n"
