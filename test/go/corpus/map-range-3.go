// Output: "12 6\n"
package main

import "fmt"

func main() {
	vals := make(map[int]int)
	vals[1] = 3
	vals[2] = 4
	vals[3] = 5
	sum, keys := 0, 0
	for key, value := range vals {
		sum += value
		keys += key
	}
	fmt.Println(sum, keys)
}
