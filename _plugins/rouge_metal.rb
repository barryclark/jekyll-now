# frozen_string_literal: true

# Rouge lexer for the Metal Shading Language, used for ```metal / ```msl fences.
# MSL is C++-based, so this is the C++ lexer plus MSL's address spaces, function
# qualifiers, vector/matrix/texture types, and common built-in functions.

require "rouge"

module Rouge
  module Lexers
    load_lexer "cpp.rb"

    class Metal < Cpp
      title "Metal"
      desc "The Metal Shading Language"
      tag "metal"
      aliases "msl"
      filenames "*.metal"
      mimetypes "text/x-metal"

      QUALIFIERS = %w[
        kernel vertex fragment visible stitchable mesh object
        device constant threadgroup thread threadgroup_imageblock ray_data object_data
      ].freeze

      SCALARS = %w[bool char uchar short ushort int uint long ulong half bfloat float].freeze

      TYPES = (
        %w[uchar ushort uint ulong half bfloat size_t ptrdiff_t] +
        SCALARS.flat_map { |t| (2..4).map { |n| "#{t}#{n}" } } +
        %w[half float].flat_map { |t| (2..4).to_a.product((2..4).to_a).map { |r, c| "#{t}#{r}x#{c}" } } +
        %w[float half].flat_map { |t| (2..4).map { |n| "packed_#{t}#{n}" } } +
        %w[
          texture1d texture1d_array texture2d texture2d_array texture2d_ms texture3d
          texturecube texturecube_array texture_buffer depth2d depth2d_array depthcube
          sampler access atomic_int atomic_uint atomic_bool atomic_float atomic
          simdgroup_matrix simdgroup_float8x8 simdgroup_half8x8 vec matrix
        ]
      ).freeze

      BUILTINS = %w[
        threadgroup_barrier simdgroup_barrier mem_flags
        simd_sum simd_prefix_inclusive_sum simd_prefix_exclusive_sum simd_product
        simd_min simd_max simd_and simd_or simd_xor simd_broadcast simd_broadcast_first
        simd_shuffle simd_shuffle_up simd_shuffle_down simd_shuffle_xor simd_shuffle_rotate_up
        simd_shuffle_rotate_down simd_all simd_any simd_ballot simd_is_first simd_active_threads_mask
        quad_sum quad_shuffle quad_broadcast
        simdgroup_load simdgroup_store simdgroup_multiply simdgroup_multiply_accumulate
        atomic_load_explicit atomic_store_explicit atomic_fetch_add_explicit
        atomic_fetch_sub_explicit atomic_fetch_min_explicit atomic_fetch_max_explicit
        atomic_exchange_explicit atomic_compare_exchange_weak_explicit memory_order_relaxed
        fma mix clamp saturate dot cross normalize length distance select
        fast precise metal
      ].freeze

      # Rouge's C/C++ lexers memoize these as `@keywords ||= super + ...`; calling
      # `super` from a subclass would run that memoization against *our* ivar and
      # drop the C++ additions, so read Cpp's sets directly and cache separately.
      def self.keywords
        @metal_keywords ||= Cpp.keywords + Set.new(QUALIFIERS)
      end

      def self.keywords_type
        @metal_keywords_type ||= Cpp.keywords_type + Set.new(TYPES)
      end

      def self.builtins
        @metal_builtins ||= Set.new(Cpp.builtins) + Set.new(BUILTINS)
      end
    end
  end
end
