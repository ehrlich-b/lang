// Refuse: unsupported import reflect
package main

import "reflect"

func main() {
	_ = reflect.TypeOf(0)
}
