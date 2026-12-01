// Output: "[3 13 23 33] [4 23] 4\n"
package main

import "fmt"

func main() {
	data := make([]int, 2, 4)
	data[0], data[1] = 3, 13
	next := append(data, 23, 33)
	fmt.Println(next, []int{4, next[2]}, cap(next))
}
