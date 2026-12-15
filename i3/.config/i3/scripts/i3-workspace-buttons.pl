#!/usr/bin/env perl
use v5.36;
use warnings;
use utf8;
use IO::Handle qw();
use FindBin    qw($Bin);
use lib "$Bin", "$ENV{HOME}/.config/i3/scripts";
use I3Connect qw(i3_connect);

STDOUT->autoflush(1);

use AnyEvent;
use JSON::XS qw(encode_json);

my $i3 = i3_connect();
$i3->connect->recv or die "Failed to connect to i3";

# i3 returns workspaces grouped by output in tree order, not sorted by
# name (e.g. A:2 can come before A:1).  Sort by monitor prefix, then
# numerically by the workspace number so the bar reads A:1 A:2 ... B:1 ...
sub cmp_workspaces {
    my ( $x, $y ) = @_;
    my ($xp, $xn) = ( $x->{name} =~ /^([^:]+):(\d+)$/ );
    my ($yp, $yn) = ( $y->{name} =~ /^([^:]+):(\d+)$/ );
    if ( defined $xp && defined $yp ) {
        return ( $xp cmp $yp ) || ( $xn <=> $yn );
    }
    return $x->{name} cmp $y->{name};
}

sub emit_workspaces {
    $i3->get_workspaces->cb(
        sub {
            my ($cv) = @_;
            my $workspaces = $cv->recv;

            # NOTE: names are passed through unmodified. A previous version
            # stripped the per-monitor suffix (1a -> 1) for display, but
            # i3bar activates buttons by the displayed name, so clicking "1"
            # created/switched to a phantom workspace literally named "1".
            my @sorted = sort { cmp_workspaces( $a, $b ) } @$workspaces;
            say encode_json( \@sorted );
        }
    );
}

my %callbacks = (
    workspace => sub { emit_workspaces() },
    output    => sub { emit_workspaces() },
);

$i3->subscribe( \%callbacks )->recv;

emit_workspaces();

AE::cv->recv;
