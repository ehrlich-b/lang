// Output: "3 6 2\n"
package main

import "fmt"

func counter(seed int) func(int) int {
	return func(step int) int {
		seed += step
		return seed
	}
}

func main() {
	f := counter(1)
	fmt.Println(f(2), f(3), counter(1)(1))
}
