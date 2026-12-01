// Output: "1.000 8.0 6\n"
package main

import "fmt"

func main() {
	v := float64(4)
	fmt.Printf("%.3f %.1f %d\n", v/4., v*2e0, int(v)+2)
}
