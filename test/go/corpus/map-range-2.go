// Output: "9 6\n"
package main

import "fmt"

func main() {
	vals := make(map[int]int)
	vals[1] = 2
	vals[2] = 3
	vals[3] = 4
	sum, keys := 0, 0
	for key, value := range vals {
		sum += value
		keys += key
	}
	fmt.Println(sum, keys)
}
