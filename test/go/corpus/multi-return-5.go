// Output: "6 15 5 7\n"
package main

import "fmt"

func split(n int) (int, int) { return n + 10, n + 1 }
func bump(n int) (out int) {
	out = n
	defer func() { out += 2 }()
	return
}

func main() {
	a, b := split(5)
	a, b = b, a
	fmt.Println(a, b, 5, bump(5))
}
