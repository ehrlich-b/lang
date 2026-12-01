// Output: "11 21 31 2\n"
package main

import "fmt"

func main() {
	data := []int{1, 11, 21}
	view := data[1:]
	view[1] = 31
	fmt.Println(view[0], 21, data[2], len(view))
}
