// Output: "9 4\n"
package main

import "fmt"

func main() {
	sum := 0
	for j := 0; j < 7; j++ {
		if j%2 == 0 {
			continue
		}
		sum += j
	}
	k := 0
	for {
		k++
		if k == 4 {
			break
		}
	}
	fmt.Println(sum, k)
}
