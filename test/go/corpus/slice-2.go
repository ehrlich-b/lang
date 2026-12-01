// Output: "[2 12 22 32] [3 22] 4\n"
package main

import "fmt"

func main() {
	data := make([]int, 2, 4)
	data[0], data[1] = 2, 12
	next := append(data, 22, 32)
	fmt.Println(next, []int{3, next[2]}, cap(next))
}
