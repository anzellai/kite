package main

import "fmt"

// Describe returns the point as text.
func Describe(p Point) string {
	return fmt.Sprintf("%d,%d", p.X, p.Y)
}
