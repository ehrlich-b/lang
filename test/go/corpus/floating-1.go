// Output: "0.250 2.0 3\n"
package main

import "fmt"

func main() {
	v := float64(1)
	fmt.Printf("%.3f %.1f %d\n", v/4., v*2e0, int(v)+2)
}
