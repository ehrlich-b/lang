// Output: "16 5\n"
package main

import "fmt"

func main() {
	sum := 0
	for j := 0; j < 8; j++ {
		if j%2 == 0 {
			continue
		}
		sum += j
	}
	k := 0
	for {
		k++
		if k == 5 {
			break
		}
	}
	fmt.Println(sum, k)
}
