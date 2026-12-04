virtualFunctionOrder
====================

Flags a member function declared before a category that must precede it.
Within each access level (public / protected / private) of a class, struct
or union (including templates), member functions must appear in this order:

1. pure virtual functions
2. virtual functions (including ``override``)
3. normal (non-virtual) functions

.. code-block:: cpp

   class Good {
   public:
       virtual void a() = 0;
       virtual void b();
       void c();
   };

   class Bad {
   public:
       void c();
       virtual void b();     // Bad — flagged, virtual after normal.
       virtual void a() = 0; // Bad — flagged, pure virtual after normal.
   };

Constructors and destructors are ignored and neither need to fit anywhere
in particular nor reset the sequence. Member variables, nested types and
other declarations are ignored too.

Disabling
---------

.. code-block:: toml

   [cpp]
   ast_check_disabled_ids = ["virtualFunctionOrder"]
