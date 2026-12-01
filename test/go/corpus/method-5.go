// Output: "8 7 9\n"
package main

import "fmt"

type Counter struct{ N int }

func (c Counter) Plus(n int) int { return c.N + n }
func (c *Counter) Add(n int)     { c.N += n }

func main() {
	c := Counter{5}
	fn := c.Plus
	c.Add(2)
	fmt.Println(fn(3), c.N, c.Plus(2))
}
