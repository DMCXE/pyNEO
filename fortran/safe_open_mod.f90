module safe_open_mod
  implicit none

  logical, save :: safe_open_use_scratch = .false.

contains

  subroutine safe_open(iunit, istat, filename, filestat, fileform)
    integer, intent(in) :: iunit
    integer, intent(out) :: istat
    character(*), intent(in) :: filename
    character(*), intent(in) :: filestat
    character(*), intent(in) :: fileform

    character(len=32) :: st
    character(len=32) :: fm

    st = adjustl(filestat)
    fm = adjustl(fileform)

    if (safe_open_use_scratch) then
      open(unit=iunit, status='scratch', form=trim(fm), action='readwrite', iostat=istat)
    else
      open(unit=iunit, file=trim(filename), status=trim(st), form=trim(fm), iostat=istat)
    end if
  end subroutine safe_open

end module safe_open_mod
