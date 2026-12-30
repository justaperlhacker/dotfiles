#!/usr/bin/env perl
# sway-multimonitor.pl — per-monitor workspaces driven by hostname-aware config
#
# Port of i3-multimonitor.pl to Sway.  Config file:
# ~/.config/sway/monitors/monitors.conf
#
# Format:
#   [destro]
#   DP-4 = A
#   DP-6 = B
#   HDMI-A-2 = C
#
# The value is the monitor prefix (primary = A, then B, C, ...).  A monitor's
# workspaces are named <prefix>:<number>, where the number is $mod+1..8.  For
# example: A:1-A:8 on the primary monitor, B:1-B:8 on the next, and so on.
#
# Sway emits an IPC `binding` event for the `nop` number-key bindings in
# workspaces.conf; this daemon maps them to the focused output's prefix.

use v5.36;
use warnings;
use FindBin qw($Bin);
use lib "$Bin";
use SwayConnect qw(i3_connect find_focused_workspace has_modifier);
use AnyEvent;
use Fcntl qw(:flock);
use JSON::XS qw(decode_json);
use Sys::Hostname;

my $CONFIG = "$ENV{HOME}/.config/sway/monitors/monitors.conf";

# Single-instance guard: at most one daemon per Sway session. The lock lives
# in XDG_RUNTIME_DIR and is released automatically when the process exits
# (including when Sway closes the IPC socket on logout).
my $RUNTIME_DIR = $ENV{XDG_RUNTIME_DIR} // '/tmp';
open my $lock_fh, '>>', "$RUNTIME_DIR/sway-multimonitor.lock"
    or die "sway-multimonitor: cannot open lock: $!\n";
flock( $lock_fh, LOCK_EX | LOCK_NB ) or exit 0;

my @PREFIXES = ( 'A' .. 'Z' );

my %MONITOR_PREFIX;

sub read_monitor_config($path) {
    my %config;
    my $section = 'default';

    if ( open my $fh, '<', $path ) {
        while ( my $line = <$fh> ) {
            chomp $line;
            $line =~ s/\s*#.*$//;
            $line =~ s/^\s+//;
            next if $line =~ /^$/;

            if ( $line =~ /^\[(.+?)\]\s*$/ ) {
                $section = $1;
                next;
            }

            if ( $line =~ /^\s*(.+?)\s*=\s*(.+?)\s*$/ ) {
                my ( $output, $prefix ) = ( $1, $2 );
                $config{$section}{$output} = $prefix;
            }
        }
        close $fh;
    }
    return \%config;
}

sub sway_outputs() {
    my $json = `swaymsg -t get_outputs -r 2>/dev/null`;
    return [] unless defined $json && length $json;
    my $outputs = eval { decode_json($json) };
    return [] unless $outputs && ref $outputs eq 'ARRAY';
    return [ grep { $_->{active} } @$outputs ];
}

sub auto_assign_prefixes( $config, $host ) {
    my %prefixes;

    # Collect explicitly configured prefixes first
    for my $section ( $host, 'default' ) {
        next unless exists $config->{$section};
        for my $output ( keys $config->{$section}->%* ) {
            $prefixes{$output} = $config->{$section}{$output};
        }
    }

    # If we're falling back to default and have unmapped outputs, auto-assign
    # A, B, C... to active outputs, focused output first then by name.
    if ( !exists $config->{$host} && exists $config->{default} ) {
        my $outputs = sway_outputs();
        my @names = map { $_->{name} } @$outputs;
        my @focused = map { $_->{name} } grep { $_->{focused} } @$outputs;
        my @order = ( @focused, sort grep { my $n = $_; !grep { $_ eq $n } @focused } @names );

        my $i = 0;
        for my $output (@order) {
            next if exists $prefixes{$output};
            $prefixes{$output} = $PREFIXES[ $i++ ] // $PREFIXES[-1];
        }
    }

    return \%prefixes;
}

my $host     = hostname();
my $cfg      = read_monitor_config($CONFIG);
my $prefixes = auto_assign_prefixes( $cfg, $host );

%MONITOR_PREFIX = %$prefixes;
my %PREFIX_OUTPUT = reverse %MONITOR_PREFIX;

# Monitor cycle order for "move to other monitor": A, B, C..., wraps around.
my @monitor_order = sort { $a cmp $b }
    keys %{ { map { $_ => 1 } values %MONITOR_PREFIX } };
my %NEXT_PREFIX;
for my $i ( 0 .. $#monitor_order ) {
    $NEXT_PREFIX{ $monitor_order[$i] } = $monitor_order[ ( $i + 1 ) % @monitor_order ];
}

my %KEYS = map { $_ => $_ } 1 .. 8;

my $sway = i3_connect();
$sway->connect->recv or die "Failed to connect to sway";

my $pending = 0;

sub on_binding($msg) {
    my $binding = $msg->{binding} or return;

    # Only the nop markers from workspaces.conf are handled here.
    my $command = $binding->{command} // '';
    return unless $command eq 'nop';

    my $symbol      = $binding->{symbol} // '';
    my $local_index = $KEYS{$symbol};
    return if $pending;
    return unless defined $local_index || $symbol eq 'b';

    $pending = 1;
    $sway->get_workspaces->cb(
        sub {
            my ($cv) = @_;
            $pending = 0;
            my $workspaces = $cv->recv;
            my $focused    = find_focused_workspace($workspaces);
            return unless $focused;

            my $prefix = $MONITOR_PREFIX{ $focused->{output} };
            return unless defined $prefix;

            my ($current_index) = ( $focused->{name} // '' ) =~ /:(\d+)$/;
            $current_index //= 1;

            my $mask = $binding->{event_state_mask};
            my $cmd;

            # Mark the moved container so focus can follow it to the target
            # output even when the target workspace already has windows.
            my $move_focus_prefix = 'mark --add _sway_mm_focus; ';
            my $move_focus_suffix = '; [con_mark="_sway_mm_focus"] focus; unmark _sway_mm_focus';

            if ( $symbol eq 'b' ) {

                # $mod+Shift+b: move the focused window to the same number
                # on the next monitor
                return unless has_modifier( $mask, 'shift' );
                my $other_prefix = $NEXT_PREFIX{$prefix} // $prefix;
                my $other_output = $PREFIX_OUTPUT{$other_prefix} // $focused->{output};
                my $target       = "$other_prefix:$current_index";
                $cmd = $move_focus_prefix
                    . "move container to workspace $target; workspace $target; "
                    . "move workspace to output $other_output"
                    . $move_focus_suffix;
            }
            else {
                my $target = "$prefix:$local_index";

                if ( has_modifier( $mask, 'ctrl' ) && has_modifier( $mask, 'shift' ) ) {
                    my $other_prefix = $NEXT_PREFIX{$prefix} // $prefix;
                    my $other_output = $PREFIX_OUTPUT{$other_prefix} // $focused->{output};
                    my $target       = "$other_prefix:$local_index";
                    $cmd = $move_focus_prefix
                        . "move container to workspace $target; workspace $target; "
                        . "move workspace to output $other_output"
                        . $move_focus_suffix;
                }
                elsif ( has_modifier( $mask, 'ctrl' ) ) {
                    $cmd = "move container to workspace $target";
                }
                elsif ( has_modifier( $mask, 'shift' ) ) {
                    $cmd = "move container to workspace $target; workspace $target";
                }
                else {
                    return if $target eq ( $focused->{name} // '' );
                    $cmd = "workspace $target";
                }
            }

            # Do not call ->recv here: we are inside an AnyEvent callback and a
            # blocking wait on a fresh condvar dies with "recursive blocking
            # wait attempted". Use the asynchronous callback form.
            $sway->command($cmd)->cb(
                sub {
                    my ($cv) = @_;
                    my $reply = $cv->recv;
                    if ($reply) {
                        for my $r (@$reply) {
                            warn "sway command failed: $cmd: "
                                . ( $r->{error} // 'unknown error' ) . "\n"
                                unless $r->{success};
                        }
                    }
                    else {
                        warn "sway command no reply: $cmd\n";
                    }
                }
            );
        }
    );
}

# Sway rejects unknown event names in SUBSCRIBE, so only list real sway
# events here (AnyEvent::I3's pseudo "_error" callback must not be passed).
my %callbacks = (
    binding  => \&on_binding,
    shutdown => sub { exit 0 },
);

my $reply = $sway->subscribe( \%callbacks )->recv;
die "Failed to subscribe to sway events\n" unless $reply->{success};

# Register the AnyEvent::I3 connection-error callback directly (passing it
# to subscribe() would put the pseudo event "_error" in the SUBSCRIBE payload,
# which Sway rejects). Exiting on socket loss prevents a stale daemon from
# lingering after Sway logs out.
$sway->{callbacks}{0xFFFFFFFF} = sub {
    warn "sway connection lost\n";
    exit 1;
};

AE::cv->recv;
