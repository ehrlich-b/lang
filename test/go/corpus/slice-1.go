// Output: "[1 11 21 31] [2 21] 4\n"
package main

import "fmt"

func main() {
	data := make([]int, 2, 4)
	data[0], data[1] = 1, 11
	next := append(data, 21, 31)
	fmt.Println(next, []int{2, next[2]}, cap(next))
}
