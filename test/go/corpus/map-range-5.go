// Output: "18 6\n"
package main

import "fmt"

func main() {
	vals := make(map[int]int)
	vals[1] = 5
	vals[2] = 6
	vals[3] = 7
	sum, keys := 0, 0
	for key, value := range vals {
		sum += value
		keys += key
	}
	fmt.Println(sum, keys)
}
