// Output: "13 23 33 2\n"
package main

import "fmt"

func main() {
	data := []int{3, 13, 23}
	view := data[1:]
	view[1] = 33
	fmt.Println(view[0], 23, data[2], len(view))
}
