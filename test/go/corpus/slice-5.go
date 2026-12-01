// Output: "[5 15 25 35] [6 25] 4\n"
package main

import "fmt"

func main() {
	data := make([]int, 2, 4)
	data[0], data[1] = 5, 15
	next := append(data, 25, 35)
	fmt.Println(next, []int{6, next[2]}, cap(next))
}
