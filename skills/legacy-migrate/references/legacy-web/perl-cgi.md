# Perl CGI / mod_perl — migration hazards

Confirm the Perl version (`perl -v`), every module used and its version (CGI.pm, DBI, DBD::*), whether it runs as plain CGI or mod_perl (under mod_perl, globals **persist between requests**), and whether `use strict` / `use warnings` / `-T` are on.

## 1. Values and context
- Scalars are both string and number. `"10" == 10.0` is true, `"abc" == 0` is true (with a warning, if warnings are on), and `"1abc" + 1 == 2`. `eq` compares strings and `==` compares numbers; mixing them up is often an existing bug that the outputs now depend on.
- **Falsy values are `undef`, `""`, `"0"` and `0`. `"0.0"`, `"00"` and `"0E0"` are true.** That differs from both PHP and JavaScript.
- `undef` silently becomes `""` or `0`. `defined($x)` and plain truthiness are not the same check.
- **Context:** the same expression behaves differently in list and scalar context. `my $n = @list` gives the count, `my ($first) = @list` gives the first element, a function can check `wantarray`, and `localtime` returns a string in scalar context and a list in list context.
- **`CGI->param('x')` in list context returns all values.** `my %h = (name => $q->param('name'))` can inject extra hash keys when a parameter is repeated, which is a known vulnerability. In scalar context it returns the first value. Capture repeated-parameter cases.
- Magic string increment: `$s = "aa"; $s++` gives `"ab"`, and `"Az"` gives `"Ba"`, `"a9"` gives `"b0"`. This is sometimes used for codes and IDs.

## 2. Numbers and dates
- `sprintf("%.2f", 2.675)` gives `2.67` (C double rounding). `int()` truncates toward zero. There is no built-in round, so check which rounding helper is used.
- Integers become doubles past 2^53 on most builds, and past 2^31 on 32-bit builds without 64-bit ints.
- `localtime` / `gmtime`: the year is offset by 1900 and the month is 0-based. `POSIX::strftime` follows the locale. `Time::Local` normalizes out-of-range values differently from `mktime`.

## 3. Strings and encoding
- Without `use utf8` and decoding layers, strings are **bytes**. `length`, `substr`, `uc` and regexes work on bytes, so Thai behaves byte-wise. Perl ≥5.8 "character" strings appear only when the code decodes (`Encode::decode`, the `:encoding(...)` layer, `CGI -utf8`). Mixing the two causes double encoding.
- `lc` / `uc` depend on the locale when `use locale` is on.
- Regexes are everywhere and they carry business rules. Perl features such as backreferences, lookbehind, recursive patterns, `(?{ })` and `\G` don't exist in Go's RE2 and are partial in other engines. Each pattern needs checking against the target engine.

## 4. Hashes, sorting, globals
- Hash order is randomized per process from Perl 5.18 onward. Before that, it was stable for a given insert sequence, so older output may have depended on it. Capture it and decide with the owner.
- `sort` without a block sorts **as strings** (`10` before `9`).
- `$_`, `@_`, `$@`, `$!`, `$/` and `$,` are implicit globals. `local` gives dynamic scope. `our` variables and `require "lib.pl"` files share the `main::` namespace.
- Under mod_perl, file-level `my` variables in scripts become closures that keep their values across requests (the "variable will not stay shared" bug). The current behavior may include values leaking between users.

## 5. Errors, I/O, processes
- `die` outside `eval` gives a 500 error, or partial output if headers were already printed. `eval { }; if ($@)` is the error-handling idiom.
- **DBI: `RaiseError` is off by default**, so failed queries return `undef` and execution continues. `AutoCommit` is on by default. `$sth->rows` is unreliable for SELECT.
- Output: the script writes `print "Content-type: text/html\n\n"` itself, so header order and spelling are observable. Without `$| = 1`, output is buffered.
- `system`, backticks, `open(my $fh, "cmd |")` and `sendmail` pipes are side effects (and often shell injection holes). Inventory all of them.
- `flock`-based file "databases" (DBM, flat files, `Storable`) are data stores that need migrating as well.
- `format` / `write` reports produce fixed-width output that downstream consumers may parse.
