// Output: "15 6\n"
package main

import "fmt"

func main() {
	vals := make(map[int]int)
	vals[1] = 4
	vals[2] = 5
	vals[3] = 6
	sum, keys := 0, 0
	for key, value := range vals {
		sum += value
		keys += key
	}
	fmt.Println(sum, keys)
}
