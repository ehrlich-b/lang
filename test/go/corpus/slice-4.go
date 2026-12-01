// Output: "[4 14 24 34] [5 24] 4\n"
package main

import "fmt"

func main() {
	data := make([]int, 2, 4)
	data[0], data[1] = 4, 14
	next := append(data, 24, 34)
	fmt.Println(next, []int{5, next[2]}, cap(next))
}
