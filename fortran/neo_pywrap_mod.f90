module neo_pywrap_mod
  use neo_precision
  use nrtype, only: dp, zero, one
  use neo_units
  use neo_control
  use neo_input
  use neo_work
  use neo_exchange
  use neo_output, only: epspar, epstot, ctrone, ctrtot, bareph, barept, drdpsi, yps, nintfp
  use neo_output, only: lambda_b, lambda_b1, lambda_b2, lambda_ps1, lambda_ps2
  use neo_spline, only: b_spl, k_spl, g_spl, p_spl, q_spl
  use sizey_bo
  use sizey_cur
  use safe_open_mod, only: safe_open_use_scratch
  implicit none
  private

  integer, parameter :: MAX_CONTEXTS = 16
  integer, parameter :: ERRMSG_LEN = 512

  type, public :: neo_context
    logical :: in_use = .false.
    logical :: boozer_loaded = .false.
    logical :: setup_ready = .false.
    logical :: geometry_ready = .false.
    logical :: assembled_ready = .false.
    logical :: solved_ready = .false.
    logical :: settings_changed = .true.
    logical :: boozer_changed = .false.
    logical :: surface_selected = .false.
    logical :: suppress_file_io = .true.

    integer :: active_surface = 0
    integer :: npsi_local = 0

    real(dp) :: psi = 0.0_dp
    real(dp) :: dpsi = 0.0_dp
    real(dp) :: reff_cumulative = 0.0_dp

    integer :: theta_n_cfg = 200
    integer :: phi_n_cfg = 200
    integer :: max_m_mode_cfg = 0
    integer :: max_n_mode_cfg = 0
    integer :: lab_swi_cfg = 0
    integer :: inp_swi_cfg = 0
    integer :: ref_swi_cfg = 2
    integer :: eout_swi_cfg = 1
    integer :: spline_test_cfg = 0
    integer :: write_progress_cfg = 0
    integer :: write_output_files_cfg = 0

    integer :: npart_cfg = 75
    integer :: multra_cfg = 2
    real(dp) :: acc_req_cfg = 0.01_dp
    integer :: no_bins_cfg = 100
    integer :: nstep_per_cfg = 75
    integer :: nstep_min_cfg = 500
    integer :: nstep_max_cfg = 2000
    integer :: calc_nstep_max_cfg = 0
    integer :: write_integrate_cfg = 0
    integer :: write_diagnostic_cfg = 0

    integer :: calc_cur_cfg = 0
    integer :: npart_cur_cfg = 200
    integer :: alpha_cur_cfg = 2
    integer :: write_cur_inte_cfg = 0

    character(len=120) :: in_file_name = '(memory)'
    character(len=120) :: out_file_name = 'neo_out.mem'
    character(len=120) :: cur_file_name = 'neo_cur.mem'
    character(len=120) :: extension_name = 'pyneo'

    logical :: lasym = .false.
    integer :: ns_full = 0
    integer :: mnmax_full = 0
    integer :: nfp_full = 1
    integer :: m0b = 0
    integer :: n0b = 0

    integer, allocatable :: ixm(:)
    integer, allocatable :: ixn(:)
    integer, allocatable :: surface_map(:)

    real(dp), allocatable :: es(:)
    real(dp), allocatable :: iota(:)
    real(dp), allocatable :: curr_pol(:)
    real(dp), allocatable :: curr_tor(:)
    real(dp), allocatable :: pprime(:)
    real(dp), allocatable :: sqrtg00(:)

    real(dp), allocatable :: rmnc(:,:)
    real(dp), allocatable :: zmns(:,:)
    real(dp), allocatable :: lmns(:,:)
    real(dp), allocatable :: bmnc(:,:)

    real(dp), allocatable :: epstot_profile(:)
    real(dp), allocatable :: reff_profile(:)
    real(dp), allocatable :: iota_profile(:)
    real(dp), allocatable :: b_ref_profile(:)
    real(dp), allocatable :: r_ref_profile(:)
    real(dp), allocatable :: yps_profile(:)
    real(dp), allocatable :: drdpsi_profile(:)
    real(dp), allocatable :: ctrone_profile(:)
    real(dp), allocatable :: ctrtot_profile(:)
    real(dp), allocatable :: bareph_profile(:)
    real(dp), allocatable :: barept_profile(:)

    integer, allocatable :: nintfp_profile(:)
    integer, allocatable :: solver_ierr_profile(:)
    integer, allocatable :: surface_index_profile(:)

    real(dp), allocatable :: epspar_last(:)
    real(dp), allocatable :: epspar_profile(:,:)

    character(len=ERRMSG_LEN) :: last_error = ''
  end type neo_context

  type(neo_context), target, save :: contexts(MAX_CONTEXTS)
  integer, save :: active_context_handle = 0

  public :: neo_create
  public :: neo_reset
  public :: neo_destroy

  public :: neo_set_resolution
  public :: neo_set_mode_limits
  public :: neo_set_transport_options
  public :: neo_set_switches
  public :: neo_set_output_options
  public :: neo_set_current_options
  public :: neo_set_file_names
  public :: neo_set_flux_surfaces
  public :: neo_use_all_surfaces

  public :: neo_set_boozer_from_arrays
  public :: neo_load_boozer_file

  public :: neo_setup
  public :: neo_select_surface
  public :: neo_build_geometry
  public :: neo_assemble
  public :: neo_solve
  public :: neo_compute_fluxes
  public :: neo_compute_diagnostics
  public :: neo_run_all

  public :: neo_get_dirty_flags
  public :: neo_get_context_sizes
  public :: neo_get_surface_map
  public :: neo_get_geometry_shape

  public :: neo_get_b
  public :: neo_get_sqrg11
  public :: neo_get_kg
  public :: neo_get_pard

  public :: neo_get_epstot_profile
  public :: neo_get_reff_profile
  public :: neo_get_iota_profile
  public :: neo_get_nintfp_profile
  public :: neo_get_epspar_last
  public :: neo_get_epspar_profile
  public :: neo_get_last_surface_scalars

  public :: neo_get_last_error

  interface
    subroutine neo_prep
    end subroutine neo_prep

    subroutine neo_init_s(psi, dpsi)
      use neo_precision
      real(kind=dp), intent(out) :: psi, dpsi
    end subroutine neo_init_s

    subroutine flint_bo()
    end subroutine flint_bo

    subroutine flint_cur()
    end subroutine flint_cur
  end interface

contains

  subroutine context_set_defaults(ctx)
    type(neo_context), intent(inout) :: ctx

    ctx%boozer_loaded = .false.
    ctx%setup_ready = .false.
    ctx%geometry_ready = .false.
    ctx%assembled_ready = .false.
    ctx%solved_ready = .false.
    ctx%settings_changed = .true.
    ctx%boozer_changed = .false.
    ctx%surface_selected = .false.
    ctx%suppress_file_io = .true.

    ctx%active_surface = 0
    ctx%npsi_local = 0

    ctx%psi = 0.0_dp
    ctx%dpsi = 0.0_dp
    ctx%reff_cumulative = 0.0_dp

    ctx%theta_n_cfg = 200
    ctx%phi_n_cfg = 200
    ctx%max_m_mode_cfg = 0
    ctx%max_n_mode_cfg = 0
    ctx%lab_swi_cfg = 0
    ctx%inp_swi_cfg = 0
    ctx%ref_swi_cfg = 2
    ctx%eout_swi_cfg = 1
    ctx%spline_test_cfg = 0
    ctx%write_progress_cfg = 0
    ctx%write_output_files_cfg = 0

    ctx%npart_cfg = 75
    ctx%multra_cfg = 2
    ctx%acc_req_cfg = 0.01_dp
    ctx%no_bins_cfg = 100
    ctx%nstep_per_cfg = 75
    ctx%nstep_min_cfg = 500
    ctx%nstep_max_cfg = 2000
    ctx%calc_nstep_max_cfg = 0
    ctx%write_integrate_cfg = 0
    ctx%write_diagnostic_cfg = 0

    ctx%calc_cur_cfg = 0
    ctx%npart_cur_cfg = 200
    ctx%alpha_cur_cfg = 2
    ctx%write_cur_inte_cfg = 0

    ctx%in_file_name = '(memory)'
    ctx%out_file_name = 'neo_out.mem'
    ctx%cur_file_name = 'neo_cur.mem'
    ctx%extension_name = 'pyneo'

    ctx%lasym = .false.
    ctx%ns_full = 0
    ctx%mnmax_full = 0
    ctx%nfp_full = 1
    ctx%m0b = 0
    ctx%n0b = 0

    ctx%last_error = ''
  end subroutine context_set_defaults

  subroutine context_clear_data(ctx, keep_boozer)
    type(neo_context), intent(inout) :: ctx
    logical, intent(in) :: keep_boozer

    if (.not. keep_boozer) then
      if (allocated(ctx%ixm)) deallocate(ctx%ixm)
      if (allocated(ctx%ixn)) deallocate(ctx%ixn)
      if (allocated(ctx%surface_map)) deallocate(ctx%surface_map)

      if (allocated(ctx%es)) deallocate(ctx%es)
      if (allocated(ctx%iota)) deallocate(ctx%iota)
      if (allocated(ctx%curr_pol)) deallocate(ctx%curr_pol)
      if (allocated(ctx%curr_tor)) deallocate(ctx%curr_tor)
      if (allocated(ctx%pprime)) deallocate(ctx%pprime)
      if (allocated(ctx%sqrtg00)) deallocate(ctx%sqrtg00)

      if (allocated(ctx%rmnc)) deallocate(ctx%rmnc)
      if (allocated(ctx%zmns)) deallocate(ctx%zmns)
      if (allocated(ctx%lmns)) deallocate(ctx%lmns)
      if (allocated(ctx%bmnc)) deallocate(ctx%bmnc)

      ctx%boozer_loaded = .false.
      ctx%ns_full = 0
      ctx%mnmax_full = 0
      ctx%nfp_full = 1
      ctx%m0b = 0
      ctx%n0b = 0
      ctx%npsi_local = 0
    end if

    if (allocated(ctx%epstot_profile)) deallocate(ctx%epstot_profile)
    if (allocated(ctx%reff_profile)) deallocate(ctx%reff_profile)
    if (allocated(ctx%iota_profile)) deallocate(ctx%iota_profile)
    if (allocated(ctx%b_ref_profile)) deallocate(ctx%b_ref_profile)
    if (allocated(ctx%r_ref_profile)) deallocate(ctx%r_ref_profile)
    if (allocated(ctx%yps_profile)) deallocate(ctx%yps_profile)
    if (allocated(ctx%drdpsi_profile)) deallocate(ctx%drdpsi_profile)
    if (allocated(ctx%ctrone_profile)) deallocate(ctx%ctrone_profile)
    if (allocated(ctx%ctrtot_profile)) deallocate(ctx%ctrtot_profile)
    if (allocated(ctx%bareph_profile)) deallocate(ctx%bareph_profile)
    if (allocated(ctx%barept_profile)) deallocate(ctx%barept_profile)

    if (allocated(ctx%nintfp_profile)) deallocate(ctx%nintfp_profile)
    if (allocated(ctx%solver_ierr_profile)) deallocate(ctx%solver_ierr_profile)
    if (allocated(ctx%surface_index_profile)) deallocate(ctx%surface_index_profile)

    if (allocated(ctx%epspar_last)) deallocate(ctx%epspar_last)
    if (allocated(ctx%epspar_profile)) deallocate(ctx%epspar_profile)

    ctx%setup_ready = .false.
    ctx%geometry_ready = .false.
    ctx%assembled_ready = .false.
    ctx%solved_ready = .false.
    ctx%surface_selected = .false.
    ctx%active_surface = 0
    ctx%psi = 0.0_dp
    ctx%dpsi = 0.0_dp
    ctx%reff_cumulative = 0.0_dp
  end subroutine context_clear_data

  subroutine set_error(ctx, message)
    type(neo_context), intent(inout) :: ctx
    character(*), intent(in) :: message
    integer :: n

    ctx%last_error = ''
    n = min(len_trim(message), ERRMSG_LEN)
    if (n > 0) ctx%last_error(1:n) = message(1:n)
  end subroutine set_error

  subroutine clear_error(ctx)
    type(neo_context), intent(inout) :: ctx
    ctx%last_error = ''
  end subroutine clear_error

  subroutine mark_setup_dirty(ctx)
    type(neo_context), intent(inout) :: ctx
    ctx%settings_changed = .true.
    ctx%setup_ready = .false.
    ctx%geometry_ready = .false.
    ctx%assembled_ready = .false.
    ctx%solved_ready = .false.
    ctx%surface_selected = .false.
    ctx%active_surface = 0
  end subroutine mark_setup_dirty

  subroutine mark_boozer_dirty(ctx)
    type(neo_context), intent(inout) :: ctx
    ctx%boozer_changed = .true.
    call mark_setup_dirty(ctx)
  end subroutine mark_boozer_dirty

  subroutine get_context(handle, ctx, status)
    integer, intent(in) :: handle
    type(neo_context), pointer :: ctx
    integer, intent(out) :: status

    nullify(ctx)
    status = 0

    if (handle < 1 .or. handle > MAX_CONTEXTS) then
      status = 1
      return
    end if

    if (.not. contexts(handle)%in_use) then
      status = 2
      return
    end if

    ctx => contexts(handle)
  end subroutine get_context

  subroutine clear_module_allocations()
    if (allocated(es)) deallocate(es)
    if (allocated(iota)) deallocate(iota)
    if (allocated(curr_pol)) deallocate(curr_pol)
    if (allocated(curr_tor)) deallocate(curr_tor)
    if (allocated(pprime)) deallocate(pprime)
    if (allocated(sqrtg00)) deallocate(sqrtg00)

    if (allocated(rmnc)) deallocate(rmnc)
    if (allocated(zmns)) deallocate(zmns)
    if (allocated(lmns)) deallocate(lmns)
    if (allocated(bmnc)) deallocate(bmnc)

    if (allocated(rmns)) deallocate(rmns)
    if (allocated(zmnc)) deallocate(zmnc)
    if (allocated(lmnc)) deallocate(lmnc)
    if (allocated(bmns)) deallocate(bmns)

    if (allocated(ixm)) deallocate(ixm)
    if (allocated(ixn)) deallocate(ixn)
    if (allocated(pixm)) deallocate(pixm)
    if (allocated(pixn)) deallocate(pixn)
    if (allocated(i_m)) deallocate(i_m)
    if (allocated(i_n)) deallocate(i_n)

    if (allocated(theta_arr)) deallocate(theta_arr)
    if (allocated(phi_arr)) deallocate(phi_arr)
    if (allocated(cosmth)) deallocate(cosmth)
    if (allocated(sinmth)) deallocate(sinmth)
    if (allocated(cosnph)) deallocate(cosnph)
    if (allocated(sinnph)) deallocate(sinnph)

    if (allocated(b)) deallocate(b)
    if (allocated(sqrg11)) deallocate(sqrg11)
    if (allocated(kg)) deallocate(kg)
    if (allocated(pard)) deallocate(pard)
    if (allocated(bqtphi)) deallocate(bqtphi)

    if (allocated(b_spl)) deallocate(b_spl)
    if (allocated(k_spl)) deallocate(k_spl)
    if (allocated(g_spl)) deallocate(g_spl)
    if (allocated(p_spl)) deallocate(p_spl)
    if (allocated(q_spl)) deallocate(q_spl)

    if (allocated(epspar)) deallocate(epspar)

    if (allocated(fluxs_arr)) deallocate(fluxs_arr)
  end subroutine clear_module_allocations

  subroutine apply_settings_to_modules(ctx)
    type(neo_context), intent(in) :: ctx

    theta_n = ctx%theta_n_cfg
    phi_n = ctx%phi_n_cfg

    max_m_mode = ctx%max_m_mode_cfg
    max_n_mode = ctx%max_n_mode_cfg

    lab_swi = ctx%lab_swi_cfg
    inp_swi = ctx%inp_swi_cfg
    ref_swi = ctx%ref_swi_cfg
    eout_swi = ctx%eout_swi_cfg

    spline_test = ctx%spline_test_cfg
    write_progress = ctx%write_progress_cfg
    write_output_files = ctx%write_output_files_cfg

    npart = ctx%npart_cfg
    multra = ctx%multra_cfg
    acc_req = ctx%acc_req_cfg
    no_bins = ctx%no_bins_cfg
    nstep_per = ctx%nstep_per_cfg
    nstep_min = ctx%nstep_min_cfg
    nstep_max = ctx%nstep_max_cfg
    calc_nstep_max = ctx%calc_nstep_max_cfg
    write_integrate = ctx%write_integrate_cfg
    write_diagnostic = ctx%write_diagnostic_cfg

    calc_cur = ctx%calc_cur_cfg
    npart_cur = ctx%npart_cur_cfg
    alpha_cur = ctx%alpha_cur_cfg
    write_cur_inte = ctx%write_cur_inte_cfg

    in_file = ctx%in_file_name
    out_file = ctx%out_file_name
    cur_file = ctx%cur_file_name
    extension = ctx%extension_name

    safe_open_use_scratch = ctx%suppress_file_io
  end subroutine apply_settings_to_modules

  subroutine build_mode_maps(ixm_in, ixn_in, i_m_out, i_n_out, pixm_out, pixn_out, status)
    integer, intent(in) :: ixm_in(:)
    integer, intent(in) :: ixn_in(:)
    integer, allocatable, intent(out) :: i_m_out(:)
    integer, allocatable, intent(out) :: i_n_out(:)
    integer, intent(out) :: pixm_out(size(ixm_in))
    integer, intent(out) :: pixn_out(size(ixn_in))
    integer, intent(out) :: status

    integer :: mnmax_local
    integer, allocatable :: tmp_m(:)
    integer, allocatable :: tmp_n(:)
    integer :: m_count, n_count
    integer :: j, k, mval, nval
    logical :: found

    status = 0
    mnmax_local = size(ixm_in)

    allocate(tmp_m(mnmax_local), tmp_n(mnmax_local), stat=status)
    if (status /= 0) return

    m_count = 0
    n_count = 0

    do j = 1, mnmax_local
      mval = ixm_in(j)
      found = .false.
      do k = 1, m_count
        if (tmp_m(k) == mval) then
          pixm_out(j) = k
          found = .true.
          exit
        end if
      end do
      if (.not. found) then
        m_count = m_count + 1
        tmp_m(m_count) = mval
        pixm_out(j) = m_count
      end if

      nval = ixn_in(j)
      found = .false.
      do k = 1, n_count
        if (tmp_n(k) == nval) then
          pixn_out(j) = k
          found = .true.
          exit
        end if
      end do
      if (.not. found) then
        n_count = n_count + 1
        tmp_n(n_count) = nval
        pixn_out(j) = n_count
      end if
    end do

    allocate(i_m_out(m_count), i_n_out(n_count), stat=status)
    if (status /= 0) then
      deallocate(tmp_m, tmp_n)
      return
    end if

    i_m_out = tmp_m(1:m_count)
    i_n_out = tmp_n(1:n_count)

    deallocate(tmp_m, tmp_n)
  end subroutine build_mode_maps

  subroutine initialize_result_storage(ctx, status)
    type(neo_context), intent(inout) :: ctx
    integer, intent(out) :: status
    integer :: nsurf, mcl

    status = 0
    nsurf = ctx%npsi_local
    mcl = ctx%multra_cfg

    if (allocated(ctx%epstot_profile)) deallocate(ctx%epstot_profile)
    if (allocated(ctx%reff_profile)) deallocate(ctx%reff_profile)
    if (allocated(ctx%iota_profile)) deallocate(ctx%iota_profile)
    if (allocated(ctx%b_ref_profile)) deallocate(ctx%b_ref_profile)
    if (allocated(ctx%r_ref_profile)) deallocate(ctx%r_ref_profile)
    if (allocated(ctx%yps_profile)) deallocate(ctx%yps_profile)
    if (allocated(ctx%drdpsi_profile)) deallocate(ctx%drdpsi_profile)
    if (allocated(ctx%ctrone_profile)) deallocate(ctx%ctrone_profile)
    if (allocated(ctx%ctrtot_profile)) deallocate(ctx%ctrtot_profile)
    if (allocated(ctx%bareph_profile)) deallocate(ctx%bareph_profile)
    if (allocated(ctx%barept_profile)) deallocate(ctx%barept_profile)
    if (allocated(ctx%nintfp_profile)) deallocate(ctx%nintfp_profile)
    if (allocated(ctx%solver_ierr_profile)) deallocate(ctx%solver_ierr_profile)
    if (allocated(ctx%surface_index_profile)) deallocate(ctx%surface_index_profile)
    if (allocated(ctx%epspar_last)) deallocate(ctx%epspar_last)
    if (allocated(ctx%epspar_profile)) deallocate(ctx%epspar_profile)

    allocate(ctx%epstot_profile(nsurf), stat=status)
    if (status /= 0) return
    allocate(ctx%reff_profile(nsurf), stat=status)
    if (status /= 0) return
    allocate(ctx%iota_profile(nsurf), stat=status)
    if (status /= 0) return
    allocate(ctx%b_ref_profile(nsurf), stat=status)
    if (status /= 0) return
    allocate(ctx%r_ref_profile(nsurf), stat=status)
    if (status /= 0) return
    allocate(ctx%yps_profile(nsurf), stat=status)
    if (status /= 0) return
    allocate(ctx%drdpsi_profile(nsurf), stat=status)
    if (status /= 0) return
    allocate(ctx%ctrone_profile(nsurf), stat=status)
    if (status /= 0) return
    allocate(ctx%ctrtot_profile(nsurf), stat=status)
    if (status /= 0) return
    allocate(ctx%bareph_profile(nsurf), stat=status)
    if (status /= 0) return
    allocate(ctx%barept_profile(nsurf), stat=status)
    if (status /= 0) return

    allocate(ctx%nintfp_profile(nsurf), stat=status)
    if (status /= 0) return
    allocate(ctx%solver_ierr_profile(nsurf), stat=status)
    if (status /= 0) return
    allocate(ctx%surface_index_profile(nsurf), stat=status)
    if (status /= 0) return

    allocate(ctx%epspar_last(mcl), stat=status)
    if (status /= 0) return
    allocate(ctx%epspar_profile(nsurf, mcl), stat=status)
    if (status /= 0) return

    ctx%epstot_profile = 0.0_dp
    ctx%reff_profile = 0.0_dp
    ctx%iota_profile = 0.0_dp
    ctx%b_ref_profile = 0.0_dp
    ctx%r_ref_profile = 0.0_dp
    ctx%yps_profile = 0.0_dp
    ctx%drdpsi_profile = 0.0_dp
    ctx%ctrone_profile = 0.0_dp
    ctx%ctrtot_profile = 0.0_dp
    ctx%bareph_profile = 0.0_dp
    ctx%barept_profile = 0.0_dp

    ctx%nintfp_profile = 0
    ctx%solver_ierr_profile = 0
    ctx%surface_index_profile = 0

    ctx%epspar_last = 0.0_dp
    ctx%epspar_profile = 0.0_dp
  end subroutine initialize_result_storage

  subroutine rebuild_solver_from_context(ctx, handle, status)
    type(neo_context), intent(inout) :: ctx
    integer, intent(in) :: handle
    integer, intent(out) :: status

    integer :: nsurf, imn, i, sidx, alloc_status, map_status
    real(dp) :: rt0_local, bmref_local

    status = 0

    if (.not. ctx%boozer_loaded) then
      call set_error(ctx, 'Boozer input has not been loaded. Call neo_set_boozer_from_arrays first.')
      status = 1
      return
    end if

    if (.not. allocated(ctx%surface_map)) then
      allocate(ctx%surface_map(ctx%ns_full), stat=alloc_status)
      if (alloc_status /= 0) then
        call set_error(ctx, 'Allocation failed for surface_map.')
        status = 1
        return
      end if
      do i = 1, ctx%ns_full
        ctx%surface_map(i) = i
      end do
    end if

    nsurf = size(ctx%surface_map)
    ctx%npsi_local = nsurf

    call clear_module_allocations()
    call apply_settings_to_modules(ctx)

    ns = nsurf
    mnmax = ctx%mnmax_full
    nfp = ctx%nfp_full
    m0b = ctx%m0b
    n0b = ctx%n0b
    if (max_m_mode <= 0) max_m_mode = m0b
    if (max_n_mode <= 0) max_n_mode = n0b * nfp
    lasym = .false.
    flux = one

    if (ns <= 0 .or. mnmax <= 0) then
      call set_error(ctx, 'Invalid Boozer dimensions in context.')
      status = 1
      return
    end if

    allocate(ixm(mnmax), ixn(mnmax), stat=alloc_status)
    if (alloc_status /= 0) then
      call set_error(ctx, 'Allocation failed for ixm/ixn.')
      status = 1
      return
    end if

    allocate(pixm(mnmax), pixn(mnmax), stat=alloc_status)
    if (alloc_status /= 0) then
      call set_error(ctx, 'Allocation failed for pixm/pixn.')
      status = 1
      return
    end if

    ixm = ctx%ixm
    ixn = ctx%ixn

    call build_mode_maps(ixm, ixn, i_m, i_n, pixm, pixn, map_status)
    if (map_status /= 0) then
      call set_error(ctx, 'Failed to build m/n mode index maps.')
      status = 1
      return
    end if

    m_max = size(i_m)
    n_max = size(i_n)

    allocate(es(ns), iota(ns), curr_pol(ns), curr_tor(ns), pprime(ns), sqrtg00(ns), stat=alloc_status)
    if (alloc_status /= 0) then
      call set_error(ctx, 'Allocation failed for scalar Boozer profiles.')
      status = 1
      return
    end if

    allocate(rmnc(ns,mnmax), zmns(ns,mnmax), lmns(ns,mnmax), bmnc(ns,mnmax), stat=alloc_status)
    if (alloc_status /= 0) then
      call set_error(ctx, 'Allocation failed for Fourier coefficient arrays.')
      status = 1
      return
    end if

    do i = 1, nsurf
      sidx = ctx%surface_map(i)
      if (sidx < 1 .or. sidx > ctx%ns_full) then
        call set_error(ctx, 'Surface index in surface_map is outside available Boozer surfaces.')
        status = 1
        return
      end if

      es(i) = ctx%es(sidx)
      iota(i) = ctx%iota(sidx)
      curr_pol(i) = ctx%curr_pol(sidx)
      curr_tor(i) = ctx%curr_tor(sidx)
      pprime(i) = ctx%pprime(sidx)
      sqrtg00(i) = ctx%sqrtg00(sidx)

      rmnc(i,:) = ctx%rmnc(sidx,:)
      zmns(i,:) = ctx%zmns(sidx,:)
      lmns(i,:) = ctx%lmns(sidx,:)
      bmnc(i,:) = ctx%bmnc(sidx,:)
    end do

    no_fluxs = nsurf
    allocate(fluxs_arr(no_fluxs), stat=alloc_status)
    if (alloc_status /= 0) then
      call set_error(ctx, 'Allocation failed for fluxs_arr.')
      status = 1
      return
    end if
    fluxs_arr = ctx%surface_map

    call neo_prep

    rt0_local = 0.0_dp
    bmref_local = 0.0_dp
    do imn = 1, mnmax
      if (ixm(imn) == 0 .and. ixn(imn) == 0) then
        rt0_local = rmnc(1, imn)
        bmref_local = bmnc(1, imn)
        exit
      end if
    end do

    if (rt0_local == zero .or. bmref_local == zero) then
      call set_error(ctx, 'Unable to determine reference modes m=0,n=0 from Boozer data.')
      status = 1
      return
    end if

    rt0 = rt0_local
    bmref = bmref_local
    rt0_g = rt0_local
    bmref_g = bmref_local

    nper = nfp
    w_u6_open = 0

    active_context_handle = handle
    ctx%setup_ready = .true.
    ctx%settings_changed = .false.
    ctx%boozer_changed = .false.
    ctx%geometry_ready = .false.
    ctx%assembled_ready = .false.
    ctx%solved_ready = .false.
    ctx%surface_selected = .false.
    ctx%active_surface = 0
    ctx%psi = 0.0_dp
    ctx%dpsi = 0.0_dp
    ctx%reff_cumulative = 0.0_dp
  end subroutine rebuild_solver_from_context

  subroutine ensure_active_context(ctx, handle, status)
    type(neo_context), intent(inout) :: ctx
    integer, intent(in) :: handle
    integer, intent(out) :: status

    status = 0

    if (.not. ctx%setup_ready) then
      call set_error(ctx, 'Context is not setup. Call neo_setup before running step functions.')
      status = 1
      return
    end if

    if (active_context_handle /= handle) then
      call rebuild_solver_from_context(ctx, handle, status)
      if (status /= 0) return

      if (ctx%active_surface > 0 .and. ctx%active_surface <= ctx%npsi_local) then
        psi_ind = ctx%active_surface
        ctx%surface_selected = .true.
      else
        ctx%surface_selected = .false.
      end if

      ctx%geometry_ready = .false.
      ctx%assembled_ready = .false.
      ctx%solved_ready = .false.
    end if
  end subroutine ensure_active_context

  subroutine neo_create(handle, status)
    integer, intent(out) :: handle
    integer, intent(out) :: status

    integer :: i

    handle = -1
    status = 0

    do i = 1, MAX_CONTEXTS
      if (.not. contexts(i)%in_use) then
        contexts(i)%in_use = .true.
        call context_set_defaults(contexts(i))
        handle = i
        return
      end if
    end do

    status = 1
  end subroutine neo_create

  subroutine neo_reset(handle, keep_boozer, status)
    integer, intent(in) :: handle
    logical, intent(in) :: keep_boozer
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    call clear_error(ctx)

    if (active_context_handle == handle) then
      call clear_module_allocations()
      active_context_handle = 0
    end if

    call context_clear_data(ctx, keep_boozer)

    if (keep_boozer) then
      ctx%settings_changed = .true.
      ctx%boozer_changed = .true.
      ctx%setup_ready = .false.
    else
      call context_set_defaults(ctx)
      ctx%in_use = .true.
    end if
  end subroutine neo_reset

  subroutine neo_destroy(handle, status)
    integer, intent(in) :: handle
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    if (active_context_handle == handle) then
      call clear_module_allocations()
      active_context_handle = 0
    end if

    call context_clear_data(ctx, .false.)
    ctx%in_use = .false.
    ctx%last_error = ''
    status = 0
  end subroutine neo_destroy

  subroutine neo_set_resolution(handle, theta_n_in, phi_n_in, status)
    integer, intent(in) :: handle
    integer, intent(in) :: theta_n_in
    integer, intent(in) :: phi_n_in
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    if (theta_n_in < 5 .or. phi_n_in < 5) then
      call set_error(ctx, 'theta_n and phi_n must both be >= 5.')
      status = 1
      return
    end if

    ctx%theta_n_cfg = theta_n_in
    ctx%phi_n_cfg = phi_n_in
    call mark_setup_dirty(ctx)
    status = 0
  end subroutine neo_set_resolution

  subroutine neo_set_mode_limits(handle, max_m_mode_in, max_n_mode_in, status)
    integer, intent(in) :: handle
    integer, intent(in) :: max_m_mode_in
    integer, intent(in) :: max_n_mode_in
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    if (max_m_mode_in < 0 .or. max_n_mode_in < 0) then
      call set_error(ctx, 'max_m_mode and max_n_mode must be non-negative.')
      status = 1
      return
    end if

    ctx%max_m_mode_cfg = max_m_mode_in
    ctx%max_n_mode_cfg = max_n_mode_in
    call mark_setup_dirty(ctx)
    status = 0
  end subroutine neo_set_mode_limits

  subroutine neo_set_transport_options(handle, npart_in, multra_in, acc_req_in, no_bins_in, &
                                       nstep_per_in, nstep_min_in, nstep_max_in, calc_nstep_max_in, status)
    integer, intent(in) :: handle
    integer, intent(in) :: npart_in
    integer, intent(in) :: multra_in
    real(dp), intent(in) :: acc_req_in
    integer, intent(in) :: no_bins_in
    integer, intent(in) :: nstep_per_in
    integer, intent(in) :: nstep_min_in
    integer, intent(in) :: nstep_max_in
    integer, intent(in) :: calc_nstep_max_in
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    if (npart_in < 3 .or. multra_in < 1) then
      call set_error(ctx, 'npart must be >=3 and multra must be >=1.')
      status = 1
      return
    end if

    if (acc_req_in <= 0.0_dp) then
      call set_error(ctx, 'acc_req must be positive.')
      status = 1
      return
    end if

    if (no_bins_in < 2 .or. nstep_per_in < 1 .or. nstep_min_in < 1 .or. nstep_max_in < nstep_min_in) then
      call set_error(ctx, 'Invalid integration controls (bins/steps).')
      status = 1
      return
    end if

    if (calc_nstep_max_in /= 0 .and. calc_nstep_max_in /= 1) then
      call set_error(ctx, 'calc_nstep_max must be 0 or 1.')
      status = 1
      return
    end if

    ctx%npart_cfg = npart_in
    ctx%multra_cfg = multra_in
    ctx%acc_req_cfg = acc_req_in
    ctx%no_bins_cfg = no_bins_in
    ctx%nstep_per_cfg = nstep_per_in
    ctx%nstep_min_cfg = nstep_min_in
    ctx%nstep_max_cfg = nstep_max_in
    ctx%calc_nstep_max_cfg = calc_nstep_max_in

    call mark_setup_dirty(ctx)
    status = 0
  end subroutine neo_set_transport_options

  subroutine neo_set_switches(handle, ref_swi_in, eout_swi_in, calc_cur_in, status)
    integer, intent(in) :: handle
    integer, intent(in) :: ref_swi_in
    integer, intent(in) :: eout_swi_in
    integer, intent(in) :: calc_cur_in
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    if (ref_swi_in /= 1 .and. ref_swi_in /= 2) then
      call set_error(ctx, 'ref_swi must be 1 or 2.')
      status = 1
      return
    end if

    if (calc_cur_in /= 0 .and. calc_cur_in /= 1) then
      call set_error(ctx, 'calc_cur must be 0 or 1.')
      status = 1
      return
    end if

    ctx%ref_swi_cfg = ref_swi_in
    ctx%eout_swi_cfg = eout_swi_in
    ctx%calc_cur_cfg = calc_cur_in

    call mark_setup_dirty(ctx)
    status = 0
  end subroutine neo_set_switches

  subroutine neo_set_output_options(handle, write_progress_in, write_output_files_in, write_integrate_in, &
                                    write_diagnostic_in, suppress_file_io_in, status)
    integer, intent(in) :: handle
    integer, intent(in) :: write_progress_in
    integer, intent(in) :: write_output_files_in
    integer, intent(in) :: write_integrate_in
    integer, intent(in) :: write_diagnostic_in
    logical, intent(in) :: suppress_file_io_in
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    ctx%write_progress_cfg = write_progress_in
    ctx%write_output_files_cfg = write_output_files_in
    ctx%write_integrate_cfg = write_integrate_in
    ctx%write_diagnostic_cfg = write_diagnostic_in
    ctx%suppress_file_io = suppress_file_io_in

    call mark_setup_dirty(ctx)
    status = 0
  end subroutine neo_set_output_options

  subroutine neo_set_current_options(handle, npart_cur_in, alpha_cur_in, write_cur_inte_in, status)
    integer, intent(in) :: handle
    integer, intent(in) :: npart_cur_in
    integer, intent(in) :: alpha_cur_in
    integer, intent(in) :: write_cur_inte_in
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    if (npart_cur_in < 2) then
      call set_error(ctx, 'npart_cur must be >= 2.')
      status = 1
      return
    end if

    if (alpha_cur_in < 1) then
      call set_error(ctx, 'alpha_cur must be >= 1.')
      status = 1
      return
    end if

    ctx%npart_cur_cfg = npart_cur_in
    ctx%alpha_cur_cfg = alpha_cur_in
    ctx%write_cur_inte_cfg = write_cur_inte_in

    call mark_setup_dirty(ctx)
    status = 0
  end subroutine neo_set_current_options

  subroutine neo_set_file_names(handle, extension_in, out_file_in, cur_file_in, status)
    integer, intent(in) :: handle
    character(len=*), intent(in) :: extension_in
    character(len=*), intent(in) :: out_file_in
    character(len=*), intent(in) :: cur_file_in
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    if (len_trim(extension_in) > 0) ctx%extension_name = extension_in
    if (len_trim(out_file_in) > 0) ctx%out_file_name = out_file_in
    if (len_trim(cur_file_in) > 0) ctx%cur_file_name = cur_file_in

    call mark_setup_dirty(ctx)
    status = 0
  end subroutine neo_set_file_names

  subroutine neo_set_flux_surfaces(handle, surfaces, status)
    integer, intent(in) :: handle
    integer, intent(in) :: surfaces(:)
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx
    integer :: i, nlocal

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    if (.not. ctx%boozer_loaded) then
      call set_error(ctx, 'Cannot set surfaces before Boozer data is loaded.')
      status = 1
      return
    end if

    nlocal = size(surfaces)
    if (nlocal < 1) then
      call set_error(ctx, 'Surface list must contain at least one index.')
      status = 1
      return
    end if

    if (allocated(ctx%surface_map)) deallocate(ctx%surface_map)
    allocate(ctx%surface_map(nlocal), stat=status)
    if (status /= 0) then
      call set_error(ctx, 'Allocation failed while setting surface_map.')
      status = 1
      return
    end if

    do i = 1, nlocal
      if (surfaces(i) < 1 .or. surfaces(i) > ctx%ns_full) then
        call set_error(ctx, 'Surface index out of range in neo_set_flux_surfaces.')
        status = 1
        return
      end if
      ctx%surface_map(i) = surfaces(i)
    end do

    ctx%npsi_local = nlocal
    call mark_setup_dirty(ctx)
    status = 0
  end subroutine neo_set_flux_surfaces

  subroutine neo_use_all_surfaces(handle, status)
    integer, intent(in) :: handle
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx
    integer :: i

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    if (.not. ctx%boozer_loaded) then
      call set_error(ctx, 'Cannot select all surfaces before Boozer data is loaded.')
      status = 1
      return
    end if

    if (allocated(ctx%surface_map)) deallocate(ctx%surface_map)
    allocate(ctx%surface_map(ctx%ns_full), stat=status)
    if (status /= 0) then
      call set_error(ctx, 'Allocation failed while creating full surface map.')
      status = 1
      return
    end if

    do i = 1, ctx%ns_full
      ctx%surface_map(i) = i
    end do

    ctx%npsi_local = ctx%ns_full
    call mark_setup_dirty(ctx)
    status = 0
  end subroutine neo_use_all_surfaces

  subroutine neo_set_boozer_from_arrays(handle, ns_in, mnmax_in, nfp_in, ixm_in, ixn_in, es_in, iota_in, &
                                        curr_pol_in, curr_tor_in, pprime_in, sqrtg00_in, rmnc_in, zmns_in, &
                                        lmns_in, bmnc_in, status)
    integer, intent(in) :: handle
    integer, intent(in) :: ns_in
    integer, intent(in) :: mnmax_in
    integer, intent(in) :: nfp_in
    integer, intent(in) :: ixm_in(mnmax_in)
    integer, intent(in) :: ixn_in(mnmax_in)
    real(dp), intent(in) :: es_in(ns_in)
    real(dp), intent(in) :: iota_in(ns_in)
    real(dp), intent(in) :: curr_pol_in(ns_in)
    real(dp), intent(in) :: curr_tor_in(ns_in)
    real(dp), intent(in) :: pprime_in(ns_in)
    real(dp), intent(in) :: sqrtg00_in(ns_in)
    real(dp), intent(in) :: rmnc_in(ns_in, mnmax_in)
    real(dp), intent(in) :: zmns_in(ns_in, mnmax_in)
    real(dp), intent(in) :: lmns_in(ns_in, mnmax_in)
    real(dp), intent(in) :: bmnc_in(ns_in, mnmax_in)
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx
    integer :: i, maxabsn

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    if (ns_in < 2 .or. mnmax_in < 1 .or. nfp_in < 1) then
      call set_error(ctx, 'Invalid Boozer dimensions (ns, mnmax, nfp).')
      status = 1
      return
    end if

    call context_clear_data(ctx, .false.)

    allocate(ctx%ixm(mnmax_in), ctx%ixn(mnmax_in), stat=status)
    if (status /= 0) then
      call set_error(ctx, 'Allocation failed for ixm/ixn in context.')
      status = 1
      return
    end if

    allocate(ctx%es(ns_in), ctx%iota(ns_in), ctx%curr_pol(ns_in), ctx%curr_tor(ns_in), &
             ctx%pprime(ns_in), ctx%sqrtg00(ns_in), stat=status)
    if (status /= 0) then
      call set_error(ctx, 'Allocation failed for scalar Boozer arrays in context.')
      status = 1
      return
    end if

    allocate(ctx%rmnc(ns_in, mnmax_in), ctx%zmns(ns_in, mnmax_in), ctx%lmns(ns_in, mnmax_in), &
             ctx%bmnc(ns_in, mnmax_in), stat=status)
    if (status /= 0) then
      call set_error(ctx, 'Allocation failed for Fourier Boozer arrays in context.')
      status = 1
      return
    end if

    ctx%ixm = ixm_in
    ctx%ixn = ixn_in
    ctx%es = es_in
    ctx%iota = iota_in
    ctx%curr_pol = curr_pol_in
    ctx%curr_tor = curr_tor_in
    ctx%pprime = pprime_in
    ctx%sqrtg00 = sqrtg00_in

    ctx%rmnc = rmnc_in
    ctx%zmns = zmns_in
    ctx%lmns = lmns_in
    ctx%bmnc = bmnc_in

    ctx%ns_full = ns_in
    ctx%mnmax_full = mnmax_in
    ctx%nfp_full = nfp_in
    ctx%m0b = maxval(ixm_in)
    maxabsn = maxval(abs(ixn_in))
    ctx%n0b = (maxabsn + nfp_in - 1) / nfp_in

    ctx%lasym = .false.
    ctx%boozer_loaded = .true.

    if (allocated(ctx%surface_map)) deallocate(ctx%surface_map)
    allocate(ctx%surface_map(ns_in), stat=status)
    if (status /= 0) then
      call set_error(ctx, 'Allocation failed for default surface_map.')
      status = 1
      return
    end if

    do i = 1, ns_in
      ctx%surface_map(i) = i
    end do
    ctx%npsi_local = ns_in

    call mark_boozer_dirty(ctx)
    status = 0
  end subroutine neo_set_boozer_from_arrays

  subroutine neo_load_boozer_file(handle, filename, status)
    integer, intent(in) :: handle
    character(len=*), intent(in) :: filename
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    call set_error(ctx, 'neo_load_boozer_file is not implemented in Fortran-only mode. Use Python helper load_boozer_file().')
    status = 1
  end subroutine neo_load_boozer_file

  subroutine neo_setup(handle, status)
    integer, intent(in) :: handle
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    call rebuild_solver_from_context(ctx, handle, status)
    if (status /= 0) return

    call initialize_result_storage(ctx, status)
    if (status /= 0) then
      call set_error(ctx, 'Failed to allocate result arrays in neo_setup.')
      status = 1
      return
    end if

    status = 0
  end subroutine neo_setup

  subroutine neo_select_surface(handle, surface_in, status)
    integer, intent(in) :: handle
    integer, intent(in) :: surface_in
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx
    integer :: i, local_idx

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    call ensure_active_context(ctx, handle, status)
    if (status /= 0) return

    local_idx = 0
    do i = 1, ctx%npsi_local
      if (ctx%surface_map(i) == surface_in) then
        local_idx = i
        exit
      end if
    end do

    if (local_idx == 0) then
      if (surface_in >= 1 .and. surface_in <= ctx%npsi_local) then
        local_idx = surface_in
      end if
    end if

    if (local_idx < 1 .or. local_idx > ctx%npsi_local) then
      call set_error(ctx, 'Requested surface is not available in the current surface map.')
      status = 1
      return
    end if

    ctx%active_surface = local_idx
    ctx%surface_selected = .true.
    ctx%geometry_ready = .false.
    ctx%assembled_ready = .false.
    ctx%solved_ready = .false.

    psi_ind = ctx%surface_map(local_idx)
    status = 0
  end subroutine neo_select_surface

  subroutine neo_build_geometry(handle, status)
    integer, intent(in) :: handle
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    call ensure_active_context(ctx, handle, status)
    if (status /= 0) return

    if (.not. ctx%surface_selected) then
      call set_error(ctx, 'No surface selected. Call neo_select_surface first.')
      status = 1
      return
    end if

    psi_ind = ctx%active_surface
    call neo_init_s(ctx%psi, ctx%dpsi)

    ctx%geometry_ready = .true.
    ctx%assembled_ready = .true.
    ctx%solved_ready = .false.

    status = 0
  end subroutine neo_build_geometry

  subroutine neo_assemble(handle, status)
    integer, intent(in) :: handle
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    if (.not. ctx%geometry_ready) then
      call set_error(ctx, 'Geometry not ready. Call neo_build_geometry first.')
      status = 1
      return
    end if

    ctx%assembled_ready = .true.
    status = 0
  end subroutine neo_assemble

  subroutine neo_solve(handle, status)
    integer, intent(in) :: handle
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    call ensure_active_context(ctx, handle, status)
    if (status /= 0) return

    if (.not. ctx%assembled_ready) then
      call set_error(ctx, 'Assembly stage not ready. Call neo_assemble first.')
      status = 1
      return
    end if

    if (ctx%suppress_file_io) then
      w_u6_open = 0
    end if

    psi_ind = ctx%active_surface

    call flint_bo()
    if (ctx%calc_cur_cfg == 1) call flint_cur()

    if (.not. allocated(ctx%epspar_last)) then
      allocate(ctx%epspar_last(ctx%multra_cfg), stat=status)
      if (status /= 0) then
        call set_error(ctx, 'Allocation failed for epspar_last in neo_solve.')
        status = 1
        return
      end if
    end if

    if (allocated(epspar)) then
      ctx%epspar_last = epspar
    else
      ctx%epspar_last = 0.0_dp
    end if

    ctx%solved_ready = .true.
    status = 0
  end subroutine neo_solve

  subroutine neo_compute_fluxes(handle, status)
    integer, intent(in) :: handle
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx
    integer :: isurf
    real(dp) :: b_ref
    real(dp) :: r_ref
    real(dp) :: scale
    real(dp) :: dpsi_eff

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    call ensure_active_context(ctx, handle, status)
    if (status /= 0) return

    if (.not. ctx%solved_ready) then
      call set_error(ctx, 'Solver stage has not run. Call neo_solve first.')
      status = 1
      return
    end if

    isurf = ctx%active_surface
    if (isurf < 1 .or. isurf > ctx%npsi_local) then
      call set_error(ctx, 'Internal active surface index is invalid in neo_compute_fluxes.')
      status = 1
      return
    end if

    select case (ctx%ref_swi_cfg)
    case (1)
      b_ref = bmref_g
      r_ref = rt0_g
    case (2)
      b_ref = bmref
      r_ref = rt0
    case default
      call set_error(ctx, 'Unsupported ref_swi in neo_compute_fluxes.')
      status = 1
      return
    end select

    scale = (b_ref / bmref) ** 2 * (r_ref / rt0) ** 2

    dpsi_eff = ctx%dpsi
    if (isurf == 1) dpsi_eff = ctx%psi

    ctx%reff_cumulative = ctx%reff_cumulative + drdpsi * dpsi_eff

    ctx%epstot_profile(isurf) = epstot * scale
    ctx%reff_profile(isurf) = ctx%reff_cumulative
    ctx%iota_profile(isurf) = iota(psi_ind)
    ctx%b_ref_profile(isurf) = b_ref
    ctx%r_ref_profile(isurf) = r_ref
    ctx%yps_profile(isurf) = yps
    ctx%drdpsi_profile(isurf) = drdpsi
    ctx%ctrone_profile(isurf) = ctrone
    ctx%ctrtot_profile(isurf) = ctrtot
    ctx%bareph_profile(isurf) = bareph
    ctx%barept_profile(isurf) = barept
    ctx%surface_index_profile(isurf) = ctx%surface_map(isurf)

    if (allocated(epspar)) then
      ctx%epspar_profile(isurf,:) = epspar * scale
      ctx%epspar_last = epspar * scale
    else
      ctx%epspar_profile(isurf,:) = 0.0_dp
      ctx%epspar_last = 0.0_dp
    end if

    status = 0
  end subroutine neo_compute_fluxes

  subroutine neo_compute_diagnostics(handle, status)
    integer, intent(in) :: handle
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx
    integer :: isurf

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    if (.not. ctx%solved_ready) then
      call set_error(ctx, 'Solver stage has not run. Diagnostics unavailable.')
      status = 1
      return
    end if

    isurf = ctx%active_surface
    if (isurf < 1 .or. isurf > ctx%npsi_local) then
      call set_error(ctx, 'Invalid active surface in neo_compute_diagnostics.')
      status = 1
      return
    end if

    ctx%nintfp_profile(isurf) = nintfp
    ctx%solver_ierr_profile(isurf) = 0

    status = 0
  end subroutine neo_compute_diagnostics

  subroutine neo_run_all(handle, status)
    integer, intent(in) :: handle
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx
    integer :: i

    call get_context(handle, ctx, status)
    if (status /= 0) return
    call clear_error(ctx)

    call ensure_active_context(ctx, handle, status)
    if (status /= 0) return

    ctx%reff_cumulative = 0.0_dp

    do i = 1, ctx%npsi_local
      call neo_select_surface(handle, ctx%surface_map(i), status)
      if (status /= 0) return

      call neo_build_geometry(handle, status)
      if (status /= 0) return

      call neo_assemble(handle, status)
      if (status /= 0) return

      call neo_solve(handle, status)
      if (status /= 0) return

      call neo_compute_fluxes(handle, status)
      if (status /= 0) return

      call neo_compute_diagnostics(handle, status)
      if (status /= 0) return
    end do

    status = 0
  end subroutine neo_run_all

  subroutine neo_get_dirty_flags(handle, boozer_changed, settings_changed, setup_ready, geometry_ready, &
                                 solved_ready, status)
    integer, intent(in) :: handle
    logical, intent(out) :: boozer_changed
    logical, intent(out) :: settings_changed
    logical, intent(out) :: setup_ready
    logical, intent(out) :: geometry_ready
    logical, intent(out) :: solved_ready
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    boozer_changed = ctx%boozer_changed
    settings_changed = ctx%settings_changed
    setup_ready = ctx%setup_ready
    geometry_ready = ctx%geometry_ready
    solved_ready = ctx%solved_ready
  end subroutine neo_get_dirty_flags

  subroutine neo_get_context_sizes(handle, nsurf, multra_out, theta_n_out, phi_n_out, status)
    integer, intent(in) :: handle
    integer, intent(out) :: nsurf
    integer, intent(out) :: multra_out
    integer, intent(out) :: theta_n_out
    integer, intent(out) :: phi_n_out
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    nsurf = ctx%npsi_local
    multra_out = ctx%multra_cfg
    theta_n_out = ctx%theta_n_cfg
    phi_n_out = ctx%phi_n_cfg
  end subroutine neo_get_context_sizes

  subroutine neo_get_surface_map(handle, surfaces, status)
    integer, intent(in) :: handle
    integer, intent(out) :: surfaces(:)
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    if (.not. allocated(ctx%surface_map)) then
      status = 1
      return
    end if

    if (size(surfaces) /= size(ctx%surface_map)) then
      status = 1
      return
    end if

    surfaces = ctx%surface_map
    status = 0
  end subroutine neo_get_surface_map

  subroutine neo_get_geometry_shape(handle, ntheta, nphi, status)
    integer, intent(in) :: handle
    integer, intent(out) :: ntheta
    integer, intent(out) :: nphi
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    ntheta = ctx%theta_n_cfg
    nphi = ctx%phi_n_cfg
    status = 0
  end subroutine neo_get_geometry_shape

  subroutine neo_get_b(handle, b_out, status)
    integer, intent(in) :: handle
    real(dp), intent(out) :: b_out(:,:)
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    call ensure_active_context(ctx, handle, status)
    if (status /= 0) return

    if (.not. ctx%geometry_ready) then
      call set_error(ctx, 'Geometry has not been built. Call neo_build_geometry first.')
      status = 1
      return
    end if

    if (size(b_out,1) /= ctx%theta_n_cfg .or. size(b_out,2) /= ctx%phi_n_cfg) then
      call set_error(ctx, 'neo_get_b output array has incompatible shape.')
      status = 1
      return
    end if

    b_out = b
    status = 0
  end subroutine neo_get_b

  subroutine neo_get_sqrg11(handle, g_out, status)
    integer, intent(in) :: handle
    real(dp), intent(out) :: g_out(:,:)
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    call ensure_active_context(ctx, handle, status)
    if (status /= 0) return

    if (.not. ctx%geometry_ready) then
      call set_error(ctx, 'Geometry has not been built. Call neo_build_geometry first.')
      status = 1
      return
    end if

    if (size(g_out,1) /= ctx%theta_n_cfg .or. size(g_out,2) /= ctx%phi_n_cfg) then
      call set_error(ctx, 'neo_get_sqrg11 output array has incompatible shape.')
      status = 1
      return
    end if

    g_out = sqrg11
    status = 0
  end subroutine neo_get_sqrg11

  subroutine neo_get_kg(handle, kg_out, status)
    integer, intent(in) :: handle
    real(dp), intent(out) :: kg_out(:,:)
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    call ensure_active_context(ctx, handle, status)
    if (status /= 0) return

    if (.not. ctx%geometry_ready) then
      call set_error(ctx, 'Geometry has not been built. Call neo_build_geometry first.')
      status = 1
      return
    end if

    if (size(kg_out,1) /= ctx%theta_n_cfg .or. size(kg_out,2) /= ctx%phi_n_cfg) then
      call set_error(ctx, 'neo_get_kg output array has incompatible shape.')
      status = 1
      return
    end if

    kg_out = kg
    status = 0
  end subroutine neo_get_kg

  subroutine neo_get_pard(handle, pard_out, status)
    integer, intent(in) :: handle
    real(dp), intent(out) :: pard_out(:,:)
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    call ensure_active_context(ctx, handle, status)
    if (status /= 0) return

    if (.not. ctx%geometry_ready) then
      call set_error(ctx, 'Geometry has not been built. Call neo_build_geometry first.')
      status = 1
      return
    end if

    if (size(pard_out,1) /= ctx%theta_n_cfg .or. size(pard_out,2) /= ctx%phi_n_cfg) then
      call set_error(ctx, 'neo_get_pard output array has incompatible shape.')
      status = 1
      return
    end if

    pard_out = pard
    status = 0
  end subroutine neo_get_pard

  subroutine neo_get_epstot_profile(handle, epstot_out, status)
    integer, intent(in) :: handle
    real(dp), intent(out) :: epstot_out(:)
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    if (.not. allocated(ctx%epstot_profile)) then
      status = 1
      return
    end if

    if (size(epstot_out) /= size(ctx%epstot_profile)) then
      status = 1
      return
    end if

    epstot_out = ctx%epstot_profile
    status = 0
  end subroutine neo_get_epstot_profile

  subroutine neo_get_reff_profile(handle, reff_out, status)
    integer, intent(in) :: handle
    real(dp), intent(out) :: reff_out(:)
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    if (.not. allocated(ctx%reff_profile)) then
      status = 1
      return
    end if

    if (size(reff_out) /= size(ctx%reff_profile)) then
      status = 1
      return
    end if

    reff_out = ctx%reff_profile
    status = 0
  end subroutine neo_get_reff_profile

  subroutine neo_get_iota_profile(handle, iota_out, status)
    integer, intent(in) :: handle
    real(dp), intent(out) :: iota_out(:)
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    if (.not. allocated(ctx%iota_profile)) then
      status = 1
      return
    end if

    if (size(iota_out) /= size(ctx%iota_profile)) then
      status = 1
      return
    end if

    iota_out = ctx%iota_profile
    status = 0
  end subroutine neo_get_iota_profile

  subroutine neo_get_nintfp_profile(handle, nintfp_out, status)
    integer, intent(in) :: handle
    integer, intent(out) :: nintfp_out(:)
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    if (.not. allocated(ctx%nintfp_profile)) then
      status = 1
      return
    end if

    if (size(nintfp_out) /= size(ctx%nintfp_profile)) then
      status = 1
      return
    end if

    nintfp_out = ctx%nintfp_profile
    status = 0
  end subroutine neo_get_nintfp_profile

  subroutine neo_get_epspar_last(handle, epspar_out, status)
    integer, intent(in) :: handle
    real(dp), intent(out) :: epspar_out(:)
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    if (.not. allocated(ctx%epspar_last)) then
      status = 1
      return
    end if

    if (size(epspar_out) /= size(ctx%epspar_last)) then
      status = 1
      return
    end if

    epspar_out = ctx%epspar_last
    status = 0
  end subroutine neo_get_epspar_last

  subroutine neo_get_epspar_profile(handle, epspar_out, status)
    integer, intent(in) :: handle
    real(dp), intent(out) :: epspar_out(:,:)
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) return

    if (.not. allocated(ctx%epspar_profile)) then
      status = 1
      return
    end if

    if (size(epspar_out,1) /= size(ctx%epspar_profile,1) .or. &
        size(epspar_out,2) /= size(ctx%epspar_profile,2)) then
      status = 1
      return
    end if

    epspar_out = ctx%epspar_profile
    status = 0
  end subroutine neo_get_epspar_profile

  subroutine neo_get_last_surface_scalars(handle, epstot_out, reff_out, iota_out, b_ref_out, r_ref_out, &
                                          yps_out, drdpsi_out, ctrone_out, ctrtot_out, bareph_out, barept_out, &
                                          nintfp_out, status)
    integer, intent(in) :: handle
    real(dp), intent(out) :: epstot_out
    real(dp), intent(out) :: reff_out
    real(dp), intent(out) :: iota_out
    real(dp), intent(out) :: b_ref_out
    real(dp), intent(out) :: r_ref_out
    real(dp), intent(out) :: yps_out
    real(dp), intent(out) :: drdpsi_out
    real(dp), intent(out) :: ctrone_out
    real(dp), intent(out) :: ctrtot_out
    real(dp), intent(out) :: bareph_out
    real(dp), intent(out) :: barept_out
    integer, intent(out) :: nintfp_out
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx
    integer :: isurf

    call get_context(handle, ctx, status)
    if (status /= 0) return

    isurf = ctx%active_surface
    if (isurf < 1 .or. isurf > ctx%npsi_local) then
      status = 1
      return
    end if

    epstot_out = ctx%epstot_profile(isurf)
    reff_out = ctx%reff_profile(isurf)
    iota_out = ctx%iota_profile(isurf)
    b_ref_out = ctx%b_ref_profile(isurf)
    r_ref_out = ctx%r_ref_profile(isurf)
    yps_out = ctx%yps_profile(isurf)
    drdpsi_out = ctx%drdpsi_profile(isurf)
    ctrone_out = ctx%ctrone_profile(isurf)
    ctrtot_out = ctx%ctrtot_profile(isurf)
    bareph_out = ctx%bareph_profile(isurf)
    barept_out = ctx%barept_profile(isurf)
    nintfp_out = ctx%nintfp_profile(isurf)

    status = 0
  end subroutine neo_get_last_surface_scalars

  subroutine neo_get_last_error(handle, message_out, status)
    integer, intent(in) :: handle
    character(len=ERRMSG_LEN), intent(out) :: message_out
    integer, intent(out) :: status

    type(neo_context), pointer :: ctx

    call get_context(handle, ctx, status)
    if (status /= 0) then
      message_out = 'Invalid context handle.'
      return
    end if

    message_out = ctx%last_error
    status = 0
  end subroutine neo_get_last_error

end module neo_pywrap_mod
