// Output: "5 8 6\n"
package main

import "fmt"

func counter(seed int) func(int) int {
	return func(step int) int {
		seed += step
		return seed
	}
}

func main() {
	f := counter(3)
	fmt.Println(f(2), f(3), counter(3)(3))
}
