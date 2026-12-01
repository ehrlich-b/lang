// Output: "0.500 4.0 4\n"
package main

import "fmt"

func main() {
	v := float64(2)
	fmt.Printf("%.3f %.1f %d\n", v/4., v*2e0, int(v)+2)
}
