package main

import "fmt"

type Point struct{ value int }
type Number int

func (p *Point) IsNil() bool { return p == nil }
func (p *Point) Value() int {
	if p == nil {
		return -1
	}
	return p.value
}
func (n *Number) IsNil() bool { return n == nil }

func main() {
	var p *Point
	var n *Number
	fmt.Println(p.IsNil(), p.Value(), n.IsNil())

	bound := p.Value
	var iface interface{ Value() int } = p
	p = &Point{value: 9}
	fmt.Println(p.IsNil(), p.Value(), p.value, bound(), iface.Value())
}

// Output: "true -1 true\nfalse 9 9 -1 -1\n"
