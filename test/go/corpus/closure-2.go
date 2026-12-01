// Output: "4 7 4\n"
package main

import "fmt"

func counter(seed int) func(int) int {
	return func(step int) int {
		seed += step
		return seed
	}
}

func main() {
	f := counter(2)
	fmt.Println(f(2), f(3), counter(2)(2))
}
