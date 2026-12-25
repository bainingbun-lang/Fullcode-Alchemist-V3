module sums
  implicit none
contains
  integer function total(a, b)
    integer, intent(in) :: a, b
    total = a + b
  end function total
end module sums
