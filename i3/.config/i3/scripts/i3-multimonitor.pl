#!/usr/bin/env perl
# i3-multimonitor.pl — per-monitor workspaces driven by hostname-aware config
#
# Config file: ~/.config/i3/monitors/monitors.conf
#
# Format:
#   [destro]
#   DisplayPort-3 = A
#   DisplayPort-5 = B
#   HDMI-A-1 = C
#
# The value is the monitor prefix (primary = A, then B, C, ...).  A monitor's
# workspaces are named <prefix>:<number>, where the number is $mod+1..8.  For
# example: A:1-A:8 on the primary monitor, B:1-B:8 on the next, and so on.
#
# The current hostname section is used; falls back to [default].  For
# [default], unmapped connected outputs are auto-assigned A, B, C... in
# xrandr order, with the primary output first.

use v5.36;
use warnings;
use FindBin qw($Bin);
use lib "$Bin";
use I3Connect qw(i3_connect find_focused_workspace has_modifier);
use AnyEvent;
use Sys::Hostname;

my $CONFIG = "$ENV{HOME}/.config/i3/monitors/monitors.conf";

my @PREFIXES = ( 'A' .. 'Z' );

my %MONITOR_PREFIX;

sub read_monitor_config($path) {
    my %config;
    my $section = 'default';

    if ( open my $fh, '<', $path ) {
        while ( my $line = <$fh> ) {
            chomp $line;
            $line         =~ s/\s*#.*$//;
            $line         =~ s/^\s+//;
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

sub auto_assign_prefixes( $config, $host ) {
    my %prefixes;

    # Collect explicitly configured prefixes first
    for my $section ( $host, 'default' ) {
        next unless exists $config->{$section};
        for my $output ( keys $config->{$section}->%* ) {
            $prefixes{$output} = $config->{$section}{$output};
        }
    }

    # If we're falling back to default and have unmapped outputs,
    # auto-assign a, b, c... to connected outputs, primary first
    if ( !exists $config->{$host} && exists $config->{default} ) {
        my @connected = `xrandr --query 2>/dev/null | awk '/ connected/ {print \$1}'`;
        chomp @connected;
        my $primary = `xrandr --query 2>/dev/null | awk '/ connected primary/ {print \$1; exit}'`;
        chomp $primary;

        my @order = grep { $_ ne $primary } @connected;
        unshift @order, $primary if $primary;

        my $i = 0;
        for my $output (@order) {
            next if exists $prefixes{$output};
            $prefixes{$output} = $PREFIXES[ $i++ ] // $PREFIXES[-1];
        }
    }

    return \%prefixes;
}

sub send_command( $i3, $cmd ) {
    my $cv = $i3->command($cmd);
    $cv->cb(
        sub {
            my ($cv) = @_;
            my $reply = $cv->recv;
            if ($reply) {
                for my $r (@$reply) {
                    warn "i3 command FAILED: $cmd\n" unless $r->{success};
                }
            }
            else {
                warn "i3 command no reply: $cmd\n";
            }
        }
    );
}

my $host     = hostname();
my $cfg      = read_monitor_config($CONFIG);
my $prefixes = auto_assign_prefixes( $cfg, $host );

%MONITOR_PREFIX = %$prefixes;
my %PREFIX_OUTPUT = reverse %MONITOR_PREFIX;

# Monitor cycle order for "move to other monitor": primary first (a), then
# the rest alphabetically; wraps around.
my @monitor_order = sort { $a cmp $b }
    keys %{ { map { $_ => 1 } values %MONITOR_PREFIX } };
my %NEXT_PREFIX;
for my $i ( 0 .. $#monitor_order ) {
    $NEXT_PREFIX{ $monitor_order[$i] } = $monitor_order[ ( $i + 1 ) % @monitor_order ];
}

my %KEYS = map { $_ => $_ } 1 .. 8;

my $i3 = i3_connect();
$i3->connect->recv or die "Failed to connect to i3";

my $pending = 0;

sub on_binding($msg) {
    my $binding = $msg->{binding} or return;
    return unless $binding->{command} eq 'nop';
    my $local_index = $KEYS{ $binding->{symbol} };
    return if $pending;
    return unless defined $local_index || $binding->{symbol} eq 'b';

    $pending = 1;
    $i3->get_workspaces->cb(
        sub {
            my ($cv) = @_;
            $pending = 0;
            my $workspaces = $cv->recv;
            my $focused    = find_focused_workspace($workspaces);
            return unless $focused;

            my $prefix = $MONITOR_PREFIX{ $focused->{output} };
            return unless defined $prefix;

            my ($current_index) = $focused->{name} =~ /(\d+)$/;
            $current_index //= 1;

            my $mask = $binding->{event_state_mask};
            my $command;

            if ( $binding->{symbol} eq 'b' ) {

                # $mod+Shift+b: move the focused window to the same number
                # on the next monitor
                return unless has_modifier( $mask, 'shift' );
                my $other_prefix = $NEXT_PREFIX{$prefix} // $prefix;
                my $other_output = $PREFIX_OUTPUT{$other_prefix} // $focused->{output};
                my $target       = "$other_prefix:$current_index";
                $command = "move container to workspace $target; workspace $target; "
                    . "move workspace to output $other_output";
            }
            else {
                my $target = "$prefix:$local_index";

                if ( has_modifier( $mask, 'ctrl' ) && has_modifier( $mask, 'shift' ) ) {
                    my $other_prefix = $NEXT_PREFIX{$prefix} // $prefix;
                    my $other_output = $PREFIX_OUTPUT{$other_prefix} // $focused->{output};
                    my $target       = "$other_prefix:$local_index";
                    $command = "move container to workspace $target; workspace $target; "
                        . "move workspace to output $other_output";
                }
                elsif ( has_modifier( $mask, 'ctrl' ) ) {
                    $command = "move container to workspace $target";
                }
                elsif ( has_modifier( $mask, 'shift' ) ) {
                    $command = "move container to workspace $target; workspace $target";
                }
                else {
                    return if $target eq ( $focused->{name} // '' );
                    $command = "workspace $target";
                }
            }
            warn "CMD: $command\n";
            send_command( $i3, $command );
        }
    );
}

my %callbacks = (
    binding  => \&on_binding,
    shutdown => sub { exit 0 if ( $_[0]{change} // '' ) eq 'restart' },
    _error   => sub { warn "i3 connection lost\n"; exit 1 },
);

my $reply = $i3->subscribe( \%callbacks )->recv;
die "Failed to subscribe to i3 events\n" unless $reply->{success};

AE::cv->recv;
