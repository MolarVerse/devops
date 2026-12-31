noThrowInConstructor
======================

Flags every ``throw`` expression written inside a constructor: in its
member initializer list, its body, or the handlers of a function-try-block.
This applies to every kind of constructor (default, copy, move, converting,
and constructor templates), defined in the class or out of line, including
constructors of class templates.

Construction that can fail belongs in a factory function. The factory does
the fallible work first and then calls a constructor that cannot fail:

.. code-block:: cpp

   class Grid {
   public:
       explicit Grid(std::size_t n) : _data(n) {
           if (n == 0)
               throw std::invalid_argument("empty grid");  // Bad — flagged.
       }

       std::vector<double> _data;
   };

   class Grid {
   public:
       static std::expected<Grid, Error> create(std::size_t n) {
           if (n == 0)
               return std::unexpected(Error::emptyGrid);  // Good.
           return Grid(std::vector<double>(n));
       }

   private:
       explicit Grid(std::vector<double> data) noexcept
           : _data(std::move(data)) {}

       std::vector<double> _data;
   };

What is flagged:

- ``throw`` anywhere in the initializer list or body, e.g.
  ``_v(x > 0 ? x : throw Error())``.
- A bare rethrow (``throw;``), also inside a ``try``/``catch`` within the
  constructor or in a function-try-block handler.
- A ``throw`` that is caught again inside the same constructor. It doesn't
  escape, but flagging it keeps the rule simple and predictable.

What is not flagged:

- **Indirect throws.** Only a literal ``throw`` written in the constructor
  itself is reported. Calls that may throw, such as ``.at()``, a helper
  function, a member's own constructor or a memory allocation
  (``std::make_unique``, building a ``std::vector``), are not traced into.
  The check stops constructors from throwing *on purpose*; it does not make
  them ``noexcept``.
- **Lambdas** defined inside a constructor, since their body usually runs
  later, not as part of the construction.
- **Local classes** defined inside a constructor. Their own constructors
  are checked separately; their other member functions are not.
- Constructor declarations without a body, ``= default`` and ``= delete``.

Configuration
--------------

This check has no options of its own. Use the generic ``exclude_paths`` key
to skip files that are allowed to throw from constructors:

.. code-block:: toml

   [cpp.ast_check_config.noThrowInConstructor]
   exclude_paths = ["src/legacy/"]

Disabling
----------

.. code-block:: toml

   [cpp]
   ast_check_disabled_ids = ["noThrowInConstructor"]
