// Output: "3 12 2 4\n"
package main

import "fmt"

func split(n int) (int, int) { return n + 10, n + 1 }
func bump(n int) (out int) {
	out = n
	defer func() { out += 2 }()
	return
}

func main() {
	a, b := split(2)
	a, b = b, a
	fmt.Println(a, b, 2, bump(2))
}
