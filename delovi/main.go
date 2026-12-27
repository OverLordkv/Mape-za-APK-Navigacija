// Deli fajl na delove po sadržaju i piše spisak njihovih otisaka, da aplikacija pri ažuriranju skine samo razlike.
// Isti postupak je u aplikaciji (map/Patch.kt); promena ovde mora i tamo.
// Upotreba: delovi fajl > fajl.delovi
package main

import (
	"bufio"
	"crypto/sha256"
	"encoding/binary"
	"fmt"
	"io"
	"os"
)

const (
	least = 2 << 10
	most  = 32 << 10
	mask  = uint64(1<<13-1) << (64 - 13) // u proseku 8 KB
)

var gear [256]uint64

func init() {
	x := uint64(0x9E3779B97F4A7C15)
	for i := range gear {
		x ^= x << 13
		x ^= x >> 7
		x ^= x << 17
		gear[i] = x
	}
}

func split(r io.Reader, each func([]byte) error) error {
	in := bufio.NewReaderSize(r, 1<<20)
	part := make([]byte, 0, most)
	var h uint64
	for {
		b, err := in.ReadByte()
		if err == io.EOF {
			break
		}
		if err != nil {
			return err
		}
		part = append(part, b)
		h = h<<1 + gear[b]
		if len(part) >= least && h&mask == 0 || len(part) == most {
			if err := each(part); err != nil {
				return err
			}
			part, h = part[:0], 0
		}
	}
	if len(part) > 0 {
		return each(part)
	}
	return nil
}

// Zaglavlje „ADVD1“, pa za svaki deo 8 bajtova otiska (SHA-256) i 4 bajta dužine.
func write(r io.Reader, w io.Writer) error {
	out := bufio.NewWriter(w)
	out.WriteString("ADVD1")
	err := split(r, func(p []byte) error {
		sum := sha256.Sum256(p)
		out.Write(sum[:8])
		return binary.Write(out, binary.BigEndian, uint32(len(p)))
	})
	if err != nil {
		return err
	}
	return out.Flush()
}

func main() {
	if err := func() error {
		f, err := os.Open(os.Args[1])
		if err != nil {
			return err
		}
		defer f.Close()
		return write(f, os.Stdout)
	}(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
