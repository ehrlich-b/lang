// Output: "15 25 35 2\n"
package main

import "fmt"

func main() {
	data := []int{5, 15, 25}
	view := data[1:]
	view[1] = 35
	fmt.Println(view[0], 25, data[2], len(view))
}
